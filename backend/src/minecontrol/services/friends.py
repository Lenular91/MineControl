"""Opening servers to friends: their port on the box, by UPnP (ADR 0032).

- Only for servers whose ``open_to_friends`` is on, and only while they run:
  opened when the process starts, closed when it exits, when the option is
  turned off or when MineControl closes.
- Leases last an hour and are renewed every half hour: a mapping MineControl
  could not close (crash, power cut) disappears from the box by itself, and
  is removed at the next launch anyway (``cleanup``).
- Opening never blocks a start and never fails it: the box is slow (discovery
  takes seconds), so everything happens in a thread, one operation at a time
  per server; a failure is only shown.
- Only this PC's ``MineControl <id>`` mappings are ever removed: another PC at
  home may run MineControl too.
"""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from sqlalchemy import select

from minecontrol.core.paths import DataLayout, resolve_within
from minecontrol.db.database import Database
from minecontrol.db.models import Server, StopReason
from minecontrol.services.errors import ConflictError, NotFoundError
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties
from minecontrol.services.upnp import Gateway, Igd, Mapping, UpnpError, discover, lan_client

logger = logging.getLogger(__name__)

RENEW_SECONDS = 1800.0
DEFAULT_PORT = 25565  # Minecraft's: no need to type it
DESCRIPTION_PREFIX = "MineControl "


class Box(Protocol):
    """What ``FriendsAccess`` needs from the box (an ``Igd``)."""

    @property
    def gateway(self) -> Gateway: ...
    def external_ip(self) -> str: ...
    def open_port(self, internal_port: int, description: str) -> int: ...
    def delete(self, external_port: int) -> None: ...
    def mappings(self) -> list[Mapping]: ...


def default_igd() -> Box:
    client = lan_client()
    return Igd(discover(client), client)


def _in_thread(action: Callable[[], None]) -> None:
    threading.Thread(target=action, name="minecontrol-friends", daemon=True).start()


def description(server_id: str) -> str:
    return f"{DESCRIPTION_PREFIX}{server_id[:8]}"


class FriendsState(StrEnum):
    CLOSED = "closed"
    OPENING = "opening"
    OPEN = "open"
    FAILED = "failed"


@dataclass(frozen=True)
class FriendsStatus:
    state: FriendsState
    address: str | None = None  # what friends type in Minecraft
    external_port: int | None = None
    error_code: str | None = None
    error_message: str | None = None


CLOSED = FriendsStatus(FriendsState.CLOSED)


@dataclass(frozen=True)
class _Opened:
    external_port: int
    internal_port: int
    description: str


def whitelist_enabled(layout: DataLayout, server_id: str) -> bool:
    try:
        path = resolve_within(layout.server_dir(server_id), PROPERTIES_FILE)
        return read_properties(path).get("white-list", "").strip().lower() == "true"
    except (OSError, ValueError):
        return False


class FriendsAccess:
    def __init__(
        self,
        database: Database,
        igd_factory: Callable[[], Box] = default_igd,
        *,
        whitelist: Callable[[str], bool],
        run: Callable[[Callable[[], None]], None] = _in_thread,
        renew_every: float = RENEW_SECONDS,
        is_running: Callable[[str], bool] | None = None,
    ) -> None:
        self.database = database
        self.igd_factory = igd_factory
        self.whitelist = whitelist
        self.run = run
        self.renew_every = renew_every
        # Servers left running by a previous MineControl tell nobody when they
        # exit: checked at each renewal.
        self.is_running = is_running
        self._lock = threading.Lock()
        self._server_locks: dict[str, threading.Lock] = {}
        self._running: set[str] = set()
        self._states: dict[str, FriendsStatus] = {}
        self._opened: dict[str, _Opened] = {}
        self._box: Box | None = None
        self._closed = False
        self._stop = threading.Event()
        self._renewer: threading.Thread | None = None

    # ------------------------------------------------------------------ queries

    def status(self, server_id: str) -> FriendsStatus:
        with self._lock:
            return self._states.get(server_id, CLOSED)

    # ------------------------------------------------------------------ events

    def on_start(self, server_id: str) -> None:
        """A ``ProcessManager`` start listener."""
        with self._lock:
            if self._closed:
                return
            self._running.add(server_id)
        self._schedule(server_id)

    def on_exit(self, server_id: str, reason: StopReason) -> None:
        """A ``ProcessManager`` exit listener."""
        with self._lock:
            self._running.discard(server_id)
        self._schedule(server_id)

    def set_open(
        self, server_id: str, open_to_friends: bool, *, running: bool, allow_public: bool = False
    ) -> None:
        """Save the option; open or close at once if the server runs."""
        with self.database.session() as session:
            server = session.get(Server, server_id)
            if server is None:
                raise NotFoundError("server_not_found", "Serveur introuvable.")
            if open_to_friends and not allow_public and not self.whitelist(server_id):
                raise ConflictError("whitelist_required", "Enable the whitelist first.")
            server.allow_public = open_to_friends and allow_public
            server.open_to_friends = open_to_friends
            session.commit()
        with self._lock:
            if running and not self._closed:
                self._running.add(server_id)
            else:
                self._running.discard(server_id)
        self._schedule(server_id)

    def cleanup(self, running_ids: set[str]) -> None:
        """At launch: remove this PC's leftovers, open the servers already running."""
        with self._lock:
            if self._closed:
                return
            self._running |= running_ids
        wanted = [server_id for server_id in running_ids if self._wanted(server_id)]
        with self._lock:
            for server_id in wanted:
                self._states[server_id] = FriendsStatus(FriendsState.OPENING)

        def work() -> None:
            self._remove_leftovers({sid[:8] for sid in wanted if self._allowed(sid)})
            for server_id in wanted:
                self._sync(server_id)

        self.run(work)

    def renew(self) -> None:
        """Add the open mappings again: their lease restarts; a lost one comes back."""
        with self._lock:
            server_ids = list(self._opened)
        for server_id in server_ids:
            if self.is_running is not None and not self.is_running(server_id):
                self.on_exit(server_id, StopReason.REQUESTED)
                continue
            self._sync(server_id, renew=True)

    def check_access(self) -> None:
        """A console command or external edit can disable the whitelist at any time."""
        with self._lock:
            ids = list(self._opened)
            stopped = set(ids) - self._running
        for server_id in ids:
            if server_id in stopped or not self._allowed(server_id):
                self._sync(server_id)

    def _allowed(self, server_id: str) -> bool:
        with self.database.session() as session:
            server = session.get(Server, server_id)
            return bool(
                server
                and server.open_to_friends
                and (server.allow_public or self.whitelist(server_id))
            )

    def start(self) -> None:
        def loop() -> None:
            deadline = time.monotonic() + self.renew_every
            while not self._stop.wait(min(5.0, self.renew_every)):
                try:
                    if time.monotonic() >= deadline:
                        self.renew()
                        deadline = time.monotonic() + self.renew_every
                    else:
                        self.check_access()
                except Exception:
                    logger.exception("Could not verify the open game ports")

        self._renewer = threading.Thread(target=loop, name="minecontrol-friends-renew", daemon=True)
        self._renewer.start()

    def shutdown(self) -> None:
        """MineControl closes: every mapping is removed (waits for those in progress)."""
        with self._lock:
            self._closed = True
            self._running.clear()
            server_ids = list(self._server_locks)
        self._stop.set()
        if self._renewer is not None:
            self._renewer.join(5)
        for server_id in server_ids:
            self._sync(server_id)

    # ------------------------------------------------------------------ work

    def _schedule(self, server_id: str) -> None:
        wanted = self._wanted(server_id)
        with self._lock:
            desired = wanted and server_id in self._running and not self._closed
            current = self._states.get(server_id, CLOSED)
            if desired and server_id not in self._opened:
                self._states[server_id] = FriendsStatus(FriendsState.OPENING)
            elif not desired and current is CLOSED and server_id not in self._server_locks:
                return  # never opened: nothing to tell the box
        self.run(lambda: self._sync(server_id))

    def _wanted(self, server_id: str) -> bool:
        with self.database.session() as session:
            server = session.get(Server, server_id)
            return server is not None and server.open_to_friends

    def _server_lock(self, server_id: str) -> threading.Lock:
        with self._lock:
            return self._server_locks.setdefault(server_id, threading.Lock())

    def _sync(self, server_id: str, *, renew: bool = False) -> None:
        """Make the box match what is wanted now (whatever the order of events)."""
        with self._server_lock(server_id):
            with self.database.session() as session:
                server = session.get(Server, server_id)
                port = server.port if server is not None else None
                wanted = server is not None and server.open_to_friends
                public = server is not None and server.allow_public
            with self._lock:
                desired = wanted and server_id in self._running and not self._closed
                opened = self._opened.get(server_id)
            try:
                if desired and port is not None:
                    if not public and not self.whitelist(server_id):
                        if opened is not None:
                            self._close(server_id, opened)
                        raise UpnpError(
                            "whitelist_required", "Activez la liste blanche avant l'ouverture."
                        )
                    if opened is None or renew:
                        self._open(server_id, port, description(server_id))
                elif opened is not None:
                    self._close(server_id, opened)
                else:
                    with self._lock:
                        self._states.pop(server_id, None)
            except Exception as exc:
                self._fail(server_id, exc)

    def _open(self, server_id: str, internal_port: int, mapping_description: str) -> None:
        box = self._gateway()
        ip = box.external_ip()
        external = box.open_port(internal_port, mapping_description)
        address = ip if external == DEFAULT_PORT else f"{ip}:{external}"
        with self._lock:
            self._opened[server_id] = _Opened(external, internal_port, mapping_description)
            self._states[server_id] = FriendsStatus(FriendsState.OPEN, address, external)
        logger.info("Server %s open to friends on port %s", server_id, external)

    def _close(self, server_id: str, opened: _Opened) -> None:
        try:
            self._gateway().delete(opened.external_port)
        except Exception as exc:
            # Keep the mapping tracked so check_access will retry. Do not
            # report a closed port when the router has not confirmed it.
            self._box = None
            raise UpnpError(
                "upnp_close_failed",
                f"Fermeture du port {opened.external_port} non confirmée. Vérifiez la box.",
            ) from exc
        with self._lock:
            self._opened.pop(server_id, None)
            self._states.pop(server_id, None)
        logger.info("Server %s closed to friends", server_id)

    def _fail(self, server_id: str, exc: Exception) -> None:
        if isinstance(exc, UpnpError):
            code, message = exc.code, exc.message
            if code in {"upnp_not_found", "upnp_failed"}:
                self._box = None  # discovered again next time (the box may have changed)
        else:
            logger.exception("Opening the port of server %s failed", server_id, exc_info=exc)
            code, message = "upnp_failed", "Erreur inattendue en parlant à la box."
        with self._lock:
            self._states[server_id] = FriendsStatus(
                FriendsState.FAILED, error_code=code, error_message=message
            )

    def _gateway(self) -> Box:
        box = self._box
        if box is None:
            box = self._box = self.igd_factory()
        return box

    def _remove_leftovers(self, running_prefixes: set[str]) -> None:
        try:
            # Several data directories (stable, preview, development) can
            # share a PC. Only clean up servers known to this database.
            with self.database.session() as session:
                owned = {sid[:8] for sid in session.scalars(select(Server.id))}
            if not owned - running_prefixes:
                return
            box = self._gateway()
            for mapping in box.mappings():
                prefix = mapping.description.removeprefix(DESCRIPTION_PREFIX)
                if (
                    mapping.description.startswith(DESCRIPTION_PREFIX)
                    and mapping.internal_client == box.gateway.local_ip
                    and prefix in owned
                    and prefix not in running_prefixes
                ):
                    box.delete(mapping.external_port)
                    logger.info("Removed a leftover mapping on port %s", mapping.external_port)
        except UpnpError as exc:
            self._box = None
            logger.info("No leftover mapping removed: %s", exc.code)
        except Exception:
            logger.exception("Removing leftover mappings failed")
