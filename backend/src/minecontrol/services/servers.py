"""Configured servers: read, create, change, delete, with their business rules.

The database constraints are the last line of defence; this service checks the
same rules first to return clear errors, plus the rules that need context
(machine RAM, running state). It does not touch server files or processes:
the installer and the process manager do.
"""

import secrets
import string
from dataclasses import dataclass
from typing import NoReturn

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from minecontrol.db.models import (
    MAX_SERVER_PORT,
    MIN_MEMORY_MB,
    MIN_SERVER_PORT,
    MINUTES_PER_DAY,
    MSMP_SECRET_LENGTH,
    Difficulty,
    EventLevel,
    GameMode,
    InstallState,
    JvmProfile,
    Server,
    ServerRun,
    ServerSoftware,
    StopReason,
)
from minecontrol.db.types import utc_now
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError
from minecontrol.services.events import EventService

MAX_NAME_LENGTH = 64
MAX_MOTD_LENGTH = 256  # colour codes count (ADR 0040)
MAX_MOTD_LINES = 2
MAX_VERSION_LENGTH = 64
MIN_PLAYERS = 1
MAX_PLAYERS = 1000
MIN_JAVA_MAJOR = 8


@dataclass(frozen=True, slots=True, kw_only=True)
class NewServer:
    name: str
    software: ServerSoftware
    minecraft_version: str
    software_build: int | None = None
    java_major: int
    memory_min_mb: int
    memory_max_mb: int
    port: int
    max_players: int
    gamemode: GameMode
    difficulty: Difficulty
    motd: str = "A Minecraft Server"
    jvm_profile: JvmProfile = JvmProfile.OPTIMIZED
    # True only when the user explicitly accepted the Minecraft EULA.
    accept_eula: bool = False
    vanilla_optimized: bool = False  # a Fabric server shown as Vanilla (ADR 0038)
    minigames: bool = False  # the lobby and its games (ADR 0053)


@dataclass(frozen=True, slots=True, kw_only=True)
class ServerChanges:
    """Fields left to None are unchanged. Version and software changes are
    upgrades, handled with installation in a later phase."""

    name: str | None = None
    memory_min_mb: int | None = None
    memory_max_mb: int | None = None
    port: int | None = None
    max_players: int | None = None
    gamemode: GameMode | None = None
    difficulty: Difficulty | None = None
    motd: str | None = None
    jvm_profile: JvmProfile | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Reliability:
    """What MineControl does on its own for a server (ADR 0023). All off by default."""

    restart_on_crash: bool = False
    daily_restart_minute: int | None = None  # minutes after local midnight
    start_with_app: bool = False


def _clean_text(field: str, value: str, max_length: int, *, allow_empty: bool = False) -> str:
    value = value.strip()
    if not value and not allow_empty:
        raise RuleViolationError(f"invalid_{field}", f"{field} must not be empty.")
    if len(value) > max_length:
        raise RuleViolationError(
            f"invalid_{field}", f"{field} must be at most {max_length} characters."
        )
    if any(not character.isprintable() for character in value):
        raise RuleViolationError(
            f"invalid_{field}", f"{field} must not contain control characters."
        )
    return value


def clean_motd(value: str) -> str:
    """Two lines at most, as Minecraft's list shows them; the spaces in front
    are kept (they centre a line), the ones at the end are not."""
    lines = value.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if len(lines) > MAX_MOTD_LINES:
        raise RuleViolationError("invalid_motd", "motd has at most 2 lines.")
    cleaned = "\n".join(line.rstrip() for line in lines).rstrip("\n")
    if len(cleaned) > MAX_MOTD_LENGTH:
        raise RuleViolationError(
            "invalid_motd", f"motd must be at most {MAX_MOTD_LENGTH} characters."
        )
    if any(not character.isprintable() for character in cleaned.replace("\n", "")):
        raise RuleViolationError("invalid_motd", "motd must not contain control characters.")
    return cleaned


def _check_range(field: str, value: int, low: int, high: int) -> None:
    if not low <= value <= high:
        raise RuleViolationError(f"invalid_{field}", f"{field} must be between {low} and {high}.")


class ServerService:
    def __init__(self, session: Session, *, system_memory_mb: int) -> None:
        self.session = session
        self.system_memory_mb = system_memory_mb
        self.events = EventService(session)

    # ------------------------------------------------------------------ read

    def list(self) -> list[Server]:
        return list(self.session.scalars(select(Server).order_by(Server.created_at, Server.id)))

    def get(self, server_id: str) -> Server:
        server = self.session.get(Server, server_id)
        if server is None:
            raise NotFoundError("server_not_found", "This server does not exist.")
        return server

    def open_run(self, server_id: str) -> ServerRun | None:
        """The run without an end: the server is running (or was, if MineControl crashed)."""
        return self.session.scalars(
            select(ServerRun).where(
                ServerRun.server_id == server_id, ServerRun.stopped_at.is_(None)
            )
        ).one_or_none()

    def running_ids(self) -> set[str]:
        return set(
            self.session.scalars(select(ServerRun.server_id).where(ServerRun.stopped_at.is_(None)))
        )

    # ------------------------------------------------------------------ write

    def create(self, new: NewServer) -> Server:
        name = _clean_text("name", new.name, MAX_NAME_LENGTH)
        version = _clean_text("minecraft_version", new.minecraft_version, MAX_VERSION_LENGTH)
        motd = clean_motd(new.motd)
        if new.software_build is not None and new.software_build < 1:
            raise RuleViolationError("invalid_software_build", "software_build must be positive.")
        if new.java_major < MIN_JAVA_MAJOR:
            raise RuleViolationError(
                "invalid_java_major", f"java_major must be at least {MIN_JAVA_MAJOR}."
            )
        self._check_settings(new.memory_min_mb, new.memory_max_mb, new.port, new.max_players)
        self._check_unique(name, new.port)

        server = Server(
            name=name,
            software=new.software,
            minecraft_version=version,
            software_build=new.software_build,
            java_major=new.java_major,
            memory_min_mb=new.memory_min_mb,
            memory_max_mb=new.memory_max_mb,
            port=new.port,
            max_players=new.max_players,
            gamemode=new.gamemode,
            difficulty=new.difficulty,
            motd=motd,
            jvm_profile=new.jvm_profile,
            eula_accepted_at=utc_now() if new.accept_eula else None,
            vanilla_optimized=new.vanilla_optimized,
            minigames=new.minigames,
        )
        self.session.add(server)
        self.events.record(EventLevel.INFO, "server.created", f"Serveur « {name} » créé", server)
        if new.accept_eula:
            self._record_eula(server)
        self._commit()
        return server

    def update(self, server_id: str, changes: ServerChanges) -> Server:
        server = self.get(server_id)
        self._ensure_stopped(server)

        name = (
            server.name
            if changes.name is None
            else _clean_text("name", changes.name, MAX_NAME_LENGTH)
        )
        motd = server.motd if changes.motd is None else clean_motd(changes.motd)
        memory_min = _pick(changes.memory_min_mb, server.memory_min_mb)
        memory_max = _pick(changes.memory_max_mb, server.memory_max_mb)
        port = _pick(changes.port, server.port)
        max_players = _pick(changes.max_players, server.max_players)
        self._check_settings(memory_min, memory_max, port, max_players)
        self._check_unique(name, port, exclude_id=server.id)

        values = {
            "name": name,
            "motd": motd,
            "memory_min_mb": memory_min,
            "memory_max_mb": memory_max,
            "port": port,
            "max_players": max_players,
            "gamemode": _pick(changes.gamemode, server.gamemode),
            "difficulty": _pick(changes.difficulty, server.difficulty),
            "jvm_profile": _pick(changes.jvm_profile, server.jvm_profile),
        }
        changed = [field for field, value in values.items() if getattr(server, field) != value]
        if not changed:
            return server
        for field in changed:
            setattr(server, field, values[field])
        self.events.record(EventLevel.INFO, "server.updated", f"Serveur « {name} » modifié", server)
        self._commit()
        return server

    def set_difficulty(self, server_id: str, difficulty: Difficulty) -> Server:
        """Allowed while the server runs: the caller applies it in game too."""
        server = self.get(server_id)
        if server.difficulty == difficulty:
            return server
        server.difficulty = difficulty
        self.events.record(
            EventLevel.INFO, "server.updated", f"Serveur « {server.name} » modifié", server
        )
        self._commit()
        return server

    def set_reliability(self, server_id: str, reliability: Reliability) -> Server:
        """Allowed while the server runs: applies from the next crash, day or launch."""
        server = self.get(server_id)
        minute = reliability.daily_restart_minute
        if minute is not None:
            _check_range("daily_restart", minute, 0, MINUTES_PER_DAY - 1)
        values = {
            "restart_on_crash": reliability.restart_on_crash,
            "daily_restart_minute": minute,
            "start_with_app": reliability.start_with_app,
        }
        if all(getattr(server, field) == value for field, value in values.items()):
            return server
        for field, value in values.items():
            setattr(server, field, value)
        self.events.record(
            EventLevel.INFO,
            "server.reliability_changed",
            f"Fiabilité de « {server.name} » modifiée",
            server,
        )
        self._commit()
        return server

    def accept_eula(self, server_id: str) -> Server:
        """Only called after the user explicitly accepted the Minecraft EULA."""
        server = self.get(server_id)
        if server.eula_accepted_at is None:
            server.eula_accepted_at = utc_now()
            self._record_eula(server)
            self._commit()
        return server

    def set_install_state(
        self,
        server_id: str,
        state: InstallState,
        *,
        build: int | None = None,
        loader_version: str | None = None,
    ) -> Server:
        """Installation progress, set by the installer; ``build`` updates Paper's build,
        ``loader_version`` the Fabric loader installed."""
        server = self.get(server_id)
        server.install_state = state
        if build is not None:
            server.software_build = build
        if loader_version is not None:
            server.loader_version = loader_version
        self._commit()
        return server

    def ensure_msmp_secret(self, server_id: str) -> str:
        """The server's management protocol secret, created on first use."""
        server = self.get(server_id)
        if server.msmp_secret is None:
            alphabet = string.ascii_letters + string.digits
            server.msmp_secret = "".join(
                secrets.choice(alphabet) for _ in range(MSMP_SECRET_LENGTH)
            )
            self._commit()
        return server.msmp_secret

    def record_start(self, server_id: str, *, pid: int, process_created_at: float) -> ServerRun:
        """Open a run for a process just started (at most one open run per server)."""
        server = self.get(server_id)
        if self.open_run(server.id) is not None:
            raise ConflictError("server_running", "This server is already running.")
        run = ServerRun(
            server_id=server.id,
            started_at=utc_now(),
            pid=pid,
            process_created_at=process_created_at,
        )
        self.session.add(run)
        self.events.record(
            EventLevel.INFO, "server.starting", f"Démarrage de « {server.name} »", server
        )
        self._commit()
        return run

    def record_stop(self, server_id: str, *, exit_code: int | None, reason: StopReason) -> None:
        """Close the open run, if any, and record why the server stopped."""
        server = self.get(server_id)
        run = self.open_run(server.id)
        if run is None:
            return
        run.stopped_at = max(utc_now(), run.started_at)
        run.exit_code = exit_code
        run.stop_reason = reason
        level, kind, text = _STOP_EVENTS[reason]
        suffix = f" (code {exit_code})" if reason is StopReason.CRASHED else ""
        self.events.record(level, kind, text.format(name=server.name) + suffix, server)
        self._commit()

    def _record_eula(self, server: Server) -> None:
        self.events.record(
            EventLevel.INFO,
            "server.eula_accepted",
            f"EULA Minecraft acceptée pour « {server.name} »",
            server,
        )

    def check_deletable(self, server_id: str, *, confirm_name: str) -> Server:
        """Raise unless the confirmation matches and the server is stopped."""
        server = self.get(server_id)
        if confirm_name.strip().casefold() != server.name.casefold():
            raise RuleViolationError(
                "confirmation_mismatch", "Type the server name to confirm the deletion."
            )
        self._ensure_stopped(server)
        return server

    def delete(self, server_id: str, *, confirm_name: str) -> None:
        """Destructive: the caller must repeat the server name to confirm."""
        server = self.check_deletable(server_id, confirm_name=confirm_name)
        name = server.name
        self.session.delete(server)
        self.events.record(EventLevel.WARNING, "server.deleted", f"Serveur « {name} » supprimé")
        self._commit()

    # ------------------------------------------------------------------ rules

    def _check_settings(self, memory_min: int, memory_max: int, port: int, players: int) -> None:
        _check_range("port", port, MIN_SERVER_PORT, MAX_SERVER_PORT)
        _check_range("max_players", players, MIN_PLAYERS, MAX_PLAYERS)
        if memory_min < MIN_MEMORY_MB:
            raise RuleViolationError(
                "invalid_memory", f"memory_min_mb must be at least {MIN_MEMORY_MB}."
            )
        if memory_max < memory_min:
            raise RuleViolationError(
                "invalid_memory", "memory_max_mb must be greater than or equal to memory_min_mb."
            )
        if memory_max > self.system_memory_mb:
            raise RuleViolationError(
                "memory_exceeds_system",
                f"memory_max_mb exceeds this machine's memory ({self.system_memory_mb} MB).",
            )

    def _check_unique(self, name: str, port: int, exclude_id: str | None = None) -> None:
        others = select(Server.id)
        if exclude_id is not None:
            others = others.where(Server.id != exclude_id)
        # The name column uses NOCASE, so this comparison ignores case.
        if self.session.scalar(others.where(Server.name == name)) is not None:
            raise ConflictError("name_taken", "Another server already uses this name.")
        if self.session.scalar(others.where(Server.port == port)) is not None:
            raise ConflictError("port_taken", "Another server already uses this port.")

    def _ensure_stopped(self, server: Server) -> None:
        if self.open_run(server.id) is not None:
            raise ConflictError("server_running", "Stop the server first.")

    def _commit(self) -> None:
        """Commit; a concurrent insert caught by a UNIQUE constraint becomes a clear error."""
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            _raise_integrity(exc)


_STOP_EVENTS: dict[StopReason, tuple[EventLevel, str, str]] = {
    StopReason.REQUESTED: (EventLevel.INFO, "server.stopped", "Serveur « {name} » arrêté"),
    StopReason.BACKEND_SHUTDOWN: (
        EventLevel.INFO,
        "server.stopped",
        "Serveur « {name} » arrêté avec MineControl",
    ),
    StopReason.CRASHED: (EventLevel.ERROR, "server.crashed", "Serveur « {name} » planté"),
    StopReason.KILLED: (
        EventLevel.WARNING,
        "server.killed",
        "Serveur « {name} » arrêté de force",
    ),
    StopReason.ORPHAN_STOPPED: (
        EventLevel.WARNING,
        "server.orphan_stopped",
        "Serveur orphelin « {name} » arrêté",
    ),
    StopReason.LOST: (
        EventLevel.WARNING,
        "server.lost",
        "Serveur « {name} » arrêté pendant que MineControl était fermé",
    ),
}


def _pick[T](value: T | None, current: T) -> T:
    return current if value is None else value


def _raise_integrity(exc: IntegrityError) -> NoReturn:
    detail = str(exc.orig)
    if "servers.name" in detail:
        raise ConflictError("name_taken", "Another server already uses this name.") from exc
    if "servers.port" in detail:
        raise ConflictError("port_taken", "Another server already uses this port.") from exc
    if "uq_server_runs_open" in detail or "server_runs.server_id" in detail:
        raise ConflictError("server_running", "Stop the server first.") from exc
    raise exc
