"""Pre-generation of a server's world with Chunky (ADR 0039).

Chunky (a server-side mod or plugin, optional for players) generates the
chunks around the spawn ahead of time, so that players never wait for the
server to create the land they walk into. MineControl drives it through the
server's console with commands it builds itself, and reads its progress from
the lines Chunky prints.
"""

import logging
import re
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import httpx2
from sqlalchemy import select
from sqlalchemy.orm import Session

from minecontrol.db.database import Database
from minecontrol.db.models import (
    EventLevel,
    InstalledPlugin,
    PluginSource,
    PregenState,
    Server,
    ServerSoftware,
    WorldPregen,
)
from minecontrol.db.types import utc_now
from minecontrol.services.errors import (
    NotFoundError,
    RuleViolationError,
    ServiceError,
    UnavailableError,
)
from minecontrol.services.events import EventService
from minecontrol.services.fabric_api import choose
from minecontrol.services.lifecycle import Lifecycle, ServerStatus
from minecontrol.services.performance_mods import CHUNKY, addon_rows, install_addons
from minecontrol.services.plugin_catalog import PluginCatalog

logger = logging.getLogger(__name__)

TICK_SECONDS = 5.0
EMPTY_DELAY = timedelta(seconds=60)  # empty this long after players left: resume
SAVE_EVERY = timedelta(seconds=5)  # progress written to the database at most this often
PREPARE_SECONDS = 45.0  # generation right after the creation, at most
READY_SECONDS = 180.0  # a first start makes the world: it may take a while
STOP_SECONDS = 120.0

RADII = (1000, 2000, 3000, 5000)  # blocks around the spawn
DEFAULT_RADIUS = 2000
BYTES_PER_CHUNK = 12 * 1024  # a generated chunk on disk: ~12.5 KB measured on 1.21.4

# "[...]: [Chunky] Task running for minecraft:overworld. Processed: 1,234 chunks (12.34%), ..."
# Minecraft 26.x writes « System chat: » before a command's message.
# Only the server's own line: a chat message ("<Bob> [Chunky] ...") does not match.
_PROGRESS = re.compile(
    r"^(?:\[[^\]]*\] ?)*(?:: )?(?:System chat: )?"
    r"\[Chunky\] Task (?P<kind>running|finished) for \S+\. "
    r"Processed: (?P<chunks>\d[\d,.\u00a0\u202f]*) chunks \((?P<percent>[\d.,]+)%\)"
)
# Chunky formats numbers in the server's locale: « 63 001 » and « 4,48 » in French.
_NOT_DIGIT = re.compile(r"\D")


@dataclass(frozen=True, slots=True)
class ChunkyProgress:
    chunks: int
    percent: float
    finished: bool


def parse_chunky(line: str) -> ChunkyProgress | None:
    match = _PROGRESS.match(line.strip())
    if match is None:
        return None
    return ChunkyProgress(
        chunks=int(_NOT_DIGIT.sub("", match["chunks"])),
        percent=float(match["percent"].replace(",", ".")),
        finished=match["kind"] == "finished",
    )


def estimated_bytes(radius_blocks: int) -> int:
    """Disk space of a square of chunks ``radius_blocks`` around the spawn."""
    side = 2 * radius_blocks // 16 + 1
    return side * side * BYTES_PER_CHUNK


def pregen_available(software: ServerSoftware) -> bool:
    """Chunky needs a loader or Paper: never on plain Vanilla."""
    return software in CHUNKY.loaders


class PregenController:
    """Drives Chunky on running servers: generates while nobody plays, pauses as
    soon as someone does, and keeps the progress Chunky prints (a console
    listener). Servers it has no row for, or that it cannot see players on
    (``players`` gives None), are left alone."""

    def __init__(
        self,
        database: Database,
        lifecycle: Callable[[Session], Lifecycle],
        players: Callable[[str], int | None],
        *,
        clock: Callable[[], datetime] = utc_now,
        tick_seconds: float = TICK_SECONDS,
        empty_delay: timedelta = EMPTY_DELAY,
    ) -> None:
        self.database = database
        self.lifecycle = lifecycle
        self.players = players
        self.clock = clock
        self.tick_seconds = tick_seconds
        self.empty_delay = empty_delay
        self._lock = threading.Lock()
        self._empty_since: dict[str, datetime] = {}
        self._saved_at: dict[str, datetime] = {}
        self._preparing: set[str] = set()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------ thread

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="pregen", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=10)

    def _loop(self) -> None:
        while not self._stop.wait(self.tick_seconds):
            try:
                self.tick()
            except Exception:  # never let the loop die
                logger.exception("Pre-generation: tick failed")

    @contextmanager
    def preparing(self, server_id: str) -> Iterator[None]:
        """The installation drives this server itself meanwhile."""
        with self._lock:
            self._preparing.add(server_id)
        try:
            yield
        finally:
            with self._lock:
                self._preparing.discard(server_id)

    # ------------------------------------------------------------------ tick

    def tick(self) -> None:
        now = self.clock()
        with self.database.session() as session:
            lifecycle = self.lifecycle(session)
            for row in session.scalars(select(WorldPregen)).all():
                with self._lock:
                    if row.server_id in self._preparing:
                        continue
                if row.state in (PregenState.DONE, PregenState.PAUSED_USER):
                    continue
                try:
                    self._handle(lifecycle, row, now)
                except ServiceError as exc:
                    logger.warning("Pre-generation of %s: %s", row.server_id, exc.code)
                session.commit()

    def _handle(self, lifecycle: Lifecycle, row: WorldPregen, now: datetime) -> None:
        server_id = row.server_id
        if lifecycle.status(server_id).status is not ServerStatus.RUNNING:
            self._empty_since.pop(server_id, None)
            if row.state is not PregenState.WAITING:
                row.state = PregenState.WAITING
            return
        count = self.players(server_id)
        if count is None or count > 0:
            self._empty_since.pop(server_id, None)
            if row.state is PregenState.RUNNING:
                lifecycle.send_internal(server_id, "chunky pause")
                row.state = PregenState.PAUSED_PLAYERS
            return
        since = self._empty_since.setdefault(server_id, now)
        if row.state is PregenState.RUNNING:
            return
        if row.state is PregenState.PAUSED_PLAYERS and now - since < self.empty_delay:
            return
        self._run(lifecycle, row)

    @staticmethod
    def _run(lifecycle: Lifecycle, row: WorldPregen) -> None:
        for command in _commands(row):
            lifecycle.send_internal(row.server_id, command)
        row.started = True
        row.state = PregenState.RUNNING

    # ------------------------------------------------------------------ creation

    def prepare(
        self,
        server_id: str,
        skip: threading.Event,
        budget: float = PREPARE_SECONDS,
        *,
        poll: float = 0.5,
    ) -> None:
        """Right after its installation: start the server, generate for ``budget``
        seconds at most (or until ``skip``), pause Chunky, stop gracefully. Raise
        if the server never got ready; it is stopped all the same."""
        with self.preparing(server_id):
            self._call(server_id, lambda lifecycle: lifecycle.start(server_id))
            try:
                if not self._wait(server_id, skip, READY_SECONDS, poll, ServerStatus.RUNNING):
                    if not skip.is_set():
                        raise TimeoutError(f"{server_id} did not get ready")
                    return
                if skip.is_set():
                    return
                self._generate(server_id, skip, budget, poll)
            finally:
                self._call(server_id, lambda lifecycle: lifecycle.stop(server_id))
                self._wait(server_id, threading.Event(), STOP_SECONDS, poll, ServerStatus.STOPPED)
                with self.database.session() as session:
                    row = session.get(WorldPregen, server_id)
                    if row is not None and row.state is not PregenState.DONE:
                        row.state = PregenState.WAITING
                        session.commit()

    def _generate(self, server_id: str, skip: threading.Event, budget: float, poll: float) -> None:
        with self.database.session() as session:
            row = _row(session, server_id)
            if row.state is PregenState.DONE:
                return
            self._run(self.lifecycle(session), row)
            session.commit()
        deadline = self.clock() + timedelta(seconds=budget)
        while not skip.is_set() and self.clock() < deadline:
            with self.database.session() as session:
                current = session.get(WorldPregen, server_id)
                if current is None or current.state is PregenState.DONE:
                    return
            skip.wait(poll)
        self._call(server_id, lambda lifecycle: lifecycle.send_internal(server_id, "chunky pause"))

    def _call(self, server_id: str, action: Callable[[Lifecycle], object]) -> None:
        with self.database.session() as session:
            action(self.lifecycle(session))
            session.commit()

    def _wait(
        self,
        server_id: str,
        skip: threading.Event,
        seconds: float,
        poll: float,
        status: ServerStatus,
    ) -> bool:
        deadline = self.clock() + timedelta(seconds=seconds)
        while self.clock() < deadline:
            with self.database.session() as session:
                if self.lifecycle(session).status(server_id).status is status:
                    return True
            if skip.wait(poll):
                return False
        return False

    # ------------------------------------------------------------------ user

    def pause(self, server_id: str) -> None:
        with self.database.session() as session:
            row = _row(session, server_id)
            if row.state is PregenState.DONE:
                return
            if row.state is PregenState.RUNNING:
                self.lifecycle(session).send_internal(server_id, "chunky pause")
            row.state = PregenState.PAUSED_USER
            session.commit()

    def resume(self, server_id: str) -> None:
        with self.database.session() as session:
            row = _row(session, server_id)
            if row.state is PregenState.PAUSED_USER:
                row.state = PregenState.WAITING
                self._empty_since.pop(server_id, None)
            session.commit()

    def set_radius(self, server_id: str, radius_blocks: int) -> None:
        if radius_blocks not in RADII:
            raise RuleViolationError(
                "invalid_radius", f"The radius must be one of {', '.join(map(str, RADII))}."
            )
        with self.database.session() as session:
            row = session.get(WorldPregen, server_id)
            if row is None:
                session.add(WorldPregen(server_id=server_id, radius_blocks=radius_blocks))
            elif row.radius_blocks != radius_blocks:
                if row.state is PregenState.RUNNING:
                    with suppress(ServiceError):  # stopping: the next run starts over anyway
                        self.lifecycle(session).send_internal(server_id, "chunky pause")
                row.radius_blocks = radius_blocks
                row.started = False  # a new task, the old one cancelled first
                row.chunks, row.percent = 0, 0.0
                if row.state is not PregenState.PAUSED_USER:
                    row.state = PregenState.WAITING
            session.commit()

    # ------------------------------------------------------------------ console

    def begin(self, server_id: str) -> None:
        self._empty_since.pop(server_id, None)

    def line(self, server_id: str, text: str) -> None:
        if "[Chunky]" not in text:
            return
        progress = parse_chunky(text)
        if progress is None:
            return
        now = self.clock()
        saved = self._saved_at.get(server_id)
        if not progress.finished and saved is not None and now - saved < SAVE_EVERY:
            return
        self._saved_at[server_id] = now
        try:
            self._save(server_id, progress)
        except Exception:
            logger.exception("Could not save the pre-generation of %s", server_id)

    def _save(self, server_id: str, progress: ChunkyProgress) -> None:
        with self.database.session() as session:
            row = session.get(WorldPregen, server_id)
            if row is None:
                return
            row.chunks, row.percent = progress.chunks, progress.percent
            if progress.finished and row.state is not PregenState.DONE:
                row.state = PregenState.DONE
                server = session.get(Server, server_id)
                EventService(session).record(
                    EventLevel.INFO,
                    "pregen.finished",
                    f"{server.name if server else server_id} : monde pré-généré jusqu'à "
                    f"{blocks_text(row.radius_blocks)} blocs",
                    server,
                )
            session.commit()

    def end(self, server_id: str) -> None:
        self._empty_since.pop(server_id, None)
        self._saved_at.pop(server_id, None)
        try:
            with self.database.session() as session:
                row = session.get(WorldPregen, server_id)
                if row is not None and row.state in (
                    PregenState.RUNNING,
                    PregenState.PAUSED_PLAYERS,
                ):
                    row.state = PregenState.WAITING
                    session.commit()
        except Exception:
            logger.exception("Could not record the stop of %s's pre-generation", server_id)


def blocks_text(radius_blocks: int) -> str:
    """« 2 000 »."""
    return f"{radius_blocks:,}".replace(",", " ")


def _commands(row: WorldPregen) -> list[str]:
    if row.started:
        return ["chunky continue"]
    return [
        "chunky cancel",  # a task left from another radius
        "chunky confirm",
        "chunky quiet 5",  # a progress line every 5 s
        "chunky spawn",
        f"chunky radius {int(row.radius_blocks)}",
        "chunky start",
    ]


def _row(session: Session, server_id: str) -> WorldPregen:
    row = session.get(WorldPregen, server_id)
    if row is None:
        raise NotFoundError("pregen_not_enabled", "Pre-generation is not enabled on this server.")
    return row


def chunky_installed(session: Session, server_id: str) -> bool:
    return (
        session.scalar(
            select(InstalledPlugin.id).where(
                InstalledPlugin.server_id == server_id,
                InstalledPlugin.source == PluginSource.MODRINTH,
                InstalledPlugin.project_id == CHUNKY.project_id,
            )
        )
        is not None
    )


def chunky_released(catalog: PluginCatalog, minecraft_version: str) -> bool | None:
    """Whether Chunky has a version for this game version; None: Modrinth could
    not be asked."""
    try:
        versions = catalog.versions(PluginSource.MODRINTH, CHUNKY.project_id, minecraft_version)
    except UnavailableError:
        return None
    except ServiceError as exc:
        logger.warning("No versions for Chunky: %s", exc.code)
        return False
    return choose(versions) is not None


def install_chunky(
    session: Session,
    server: Server,
    catalog: PluginCatalog,
    client: httpx2.Client,
    server_dir: Path,
    *,
    cancel: threading.Event | None = None,
) -> None:
    """Chunky (and what it requires) on a stopped server, remembered like a mod
    from the catalogue; raise if Chunky could not be installed."""
    present = set(
        session.scalars(
            select(InstalledPlugin.project_id).where(
                InstalledPlugin.server_id == server.id,
                InstalledPlugin.source == PluginSource.MODRINTH,
            )
        )
    )
    if CHUNKY.project_id in present:
        return
    result = install_addons(
        catalog,
        client,
        server_dir,
        server.software,
        server.minecraft_version,
        (CHUNKY,),
        cancel=cancel,
        present=present,
    )
    session.add_all(addon_rows(server.id, result))
    if not any(item.project_id == CHUNKY.project_id for item in result.installed):
        session.commit()  # a dependency that did install stays remembered
        if CHUNKY.name in result.missing:
            raise RuleViolationError(
                "chunky_not_released",
                f"Chunky has no version for Minecraft {server.minecraft_version} yet.",
            )
        raise UnavailableError(
            "chunky_unavailable",
            f"Chunky could not be installed for {server.software.value} "
            f"{server.minecraft_version}.",
        )
