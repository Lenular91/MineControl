"""Servers left running by a MineControl crash (ADR 0002, 0010).

At startup, every run still open in the database is checked:

- the process with that PID exists, was created at the recorded time (a PID
  can be reused) and runs ``server.jar``: it is an **orphan**. It is reported,
  never killed automatically, and watched until it exits;
- otherwise the server stopped while MineControl was closed: the run is
  closed as *lost*.

An orphan's standard input is gone, so ``stop`` cannot be sent. Two ways out:

- **graceful**, through the management protocol (MSMP, Minecraft 1.21.9+),
  enabled by MineControl on 127.0.0.1 with a random secret;
- **forced**, confirmed by the user: right away for versions without MSMP,
  otherwise only after a graceful stop has been waiting for too long.
"""

import contextlib
import json
import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import psutil
from sqlalchemy import select
from websockets.exceptions import WebSocketException
from websockets.sync.client import connect

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.models import EventLevel, ServerRun, StopReason
from minecontrol.db.types import utc_now
from minecontrol.services.errors import ConflictError, RuleViolationError, UnavailableError
from minecontrol.services.server_files import SERVER_JAR
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties
from minecontrol.services.servers import ServerService

logger = logging.getLogger(__name__)

STOP_TIMEOUT_SECONDS = 60.0
MSMP_TIMEOUT_SECONDS = 5.0
CREATE_TIME_TOLERANCE = 0.01  # seconds: the value is stored as a float
WATCH_INTERVAL = 1.0


@dataclass(frozen=True, slots=True)
class MsmpEndpoint:
    port: int
    secret: str


def msmp_endpoint(directory: Path) -> MsmpEndpoint | None:
    """The management server the process was started with, if enabled."""
    values = read_properties(directory / PROPERTIES_FILE)
    if values.get("management-server-enabled") != "true":
        return None
    if values.get("management-server-host") != "127.0.0.1":
        return None
    port, secret = (
        values.get("management-server-port", ""),
        values.get("management-server-secret", ""),
    )
    if not port.isdigit() or not 0 < int(port) < 65536 or not secret:
        return None
    return MsmpEndpoint(int(port), secret)


def msmp_stop(endpoint: MsmpEndpoint) -> None:
    """Ask the server to stop (``minecraft:server/stop``, JSON-RPC over WebSocket)."""
    request = {"jsonrpc": "2.0", "id": 1, "method": "minecraft:server/stop"}
    try:
        with connect(
            f"ws://127.0.0.1:{endpoint.port}",
            additional_headers={"Authorization": f"Bearer {endpoint.secret}"},
            open_timeout=MSMP_TIMEOUT_SECONDS,
            close_timeout=MSMP_TIMEOUT_SECONDS,
        ) as websocket:
            websocket.send(json.dumps(request))
            deadline = time.monotonic() + MSMP_TIMEOUT_SECONDS
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                message = json.loads(websocket.recv(timeout=remaining))
                if isinstance(message, dict) and message.get("id") == 1:
                    break
    except (OSError, TimeoutError, WebSocketException, ValueError) as exc:
        logger.warning("MSMP stop on port %s failed: %s", endpoint.port, exc)
        raise UnavailableError(
            "msmp_unreachable", "The server's management protocol did not answer."
        ) from exc
    if "error" in message:
        raise UnavailableError("msmp_unreachable", "The server refused to stop.")


def _listening(process: psutil.Process, directory: Path) -> MsmpEndpoint | None:
    """MSMP only if the process really listens on its port (1.21.9+ does)."""
    endpoint = msmp_endpoint(directory)
    if endpoint is None:
        return None
    try:
        connections = process.net_connections(kind="tcp")
    except psutil.Error:
        return endpoint  # cannot tell: let the call decide
    listening = any(
        connection.status == psutil.CONN_LISTEN and connection.laddr.port == endpoint.port
        for connection in connections
    )
    return endpoint if listening else None


def identify(run: ServerRun, directory: Path) -> psutil.Process | None:
    """The run's process if it is still this server, else None (PID reuse-proof)."""
    try:
        process = psutil.Process(run.pid)
        if abs(process.create_time() - run.process_created_at) > CREATE_TIME_TOLERANCE:
            return None
        if SERVER_JAR not in process.cmdline():
            return None
        try:
            if Path(process.cwd()).resolve() != directory.resolve():
                return None
        except psutil.AccessDenied:
            pass  # the command line and creation time already match
    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
        return None
    return process


@dataclass(frozen=True, slots=True)
class OrphanInfo:
    server_id: str
    pid: int
    started_at: datetime
    graceful_stop_available: bool  # MSMP enabled for this process
    stop_requested_at: datetime | None
    can_force_stop: bool


class _Orphan:
    def __init__(
        self, server_id: str, run: ServerRun, process: psutil.Process, msmp: MsmpEndpoint | None
    ) -> None:
        self.server_id = server_id
        self.pid = run.pid
        self.started_at = run.started_at
        self.process = process
        self.msmp = msmp
        self.stop_requested_at: datetime | None = None
        self.stop_requested_monotonic: float | None = None
        self.forced = False
        self.exited = threading.Event()


class OrphanManager:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        *,
        system_memory_mb: int,
        stop_timeout: float = STOP_TIMEOUT_SECONDS,
        identify: Callable[[ServerRun, Path], psutil.Process | None] = identify,
        graceful_stop: Callable[[MsmpEndpoint], None] = msmp_stop,
    ) -> None:
        self.database = database
        self.layout = layout
        self.system_memory_mb = system_memory_mb
        self.stop_timeout = stop_timeout
        self.identify = identify
        self.graceful_stop = graceful_stop
        self._lock = threading.Lock()
        self._orphans: dict[str, _Orphan] = {}
        self._closing = threading.Event()

    # ------------------------------------------------------------------ startup

    def scan(self) -> None:
        """Check every open run: orphan (still running) or lost (gone)."""
        with self.database.session() as session:
            service = ServerService(session, system_memory_mb=self.system_memory_mb)
            runs = list(session.scalars(select(ServerRun).where(ServerRun.stopped_at.is_(None))))
            for run in runs:
                server = service.get(run.server_id)
                directory = self.layout.server_dir(server.id)
                process = self.identify(run, directory)
                if process is None:
                    service.record_stop(server.id, exit_code=None, reason=StopReason.LOST)
                    continue
                orphan = _Orphan(server.id, run, process, _listening(process, directory))
                with self._lock:
                    self._orphans[server.id] = orphan
                service.events.record(
                    EventLevel.WARNING,
                    "server.orphan_found",
                    f"Serveur « {server.name} » toujours en marche après un arrêt "
                    "inattendu de MineControl",
                    server,
                )
                session.commit()
                threading.Thread(
                    target=self._watch,
                    args=(orphan,),
                    name=f"orphan-{server.id[:8]}",
                    daemon=True,
                ).start()
                logger.warning("Orphan server %s found (pid %s)", server.id, run.pid)

    # ------------------------------------------------------------------ queries

    def info(self, server_id: str) -> OrphanInfo | None:
        with self._lock:
            orphan = self._orphans.get(server_id)
            return self._info(orphan) if orphan else None

    def all_info(self) -> dict[str, OrphanInfo]:
        with self._lock:
            return {key: self._info(orphan) for key, orphan in self._orphans.items()}

    # ------------------------------------------------------------------ actions

    def stop(self, server_id: str) -> OrphanInfo:
        """Graceful stop through MSMP."""
        with self._lock:
            orphan = self._get(server_id)
            if orphan.msmp is None:
                raise RuleViolationError(
                    "graceful_stop_unavailable",
                    "This server cannot be stopped normally once orphaned: use a forced stop.",
                )
            endpoint = orphan.msmp
        try:
            self.graceful_stop(endpoint)  # outside the lock: network call
        except UnavailableError:
            with self._lock:
                orphan.msmp = None  # no graceful way after all: forced stop allowed
            raise
        with self._lock:
            if orphan.stop_requested_at is None:
                orphan.stop_requested_at = utc_now()
                orphan.stop_requested_monotonic = time.monotonic()
            return self._info(orphan)

    def force_stop(self, server_id: str) -> OrphanInfo:
        """Confirmed by the user; allowed when no graceful stop is possible or it timed out."""
        with self._lock:
            orphan = self._get(server_id)
            if not self._can_force(orphan):
                raise ConflictError(
                    "graceful_stop_pending",
                    "Ask for a normal stop first and wait for it to time out.",
                )
            orphan.forced = True
            # psutil checks the process is still the same one; if it exited
            # meanwhile, the watcher records it.
            with contextlib.suppress(psutil.NoSuchProcess):
                orphan.process.kill()
            return self._info(orphan)

    def shutdown(self) -> None:
        """Stop watching (orphans are left as they are, and found again next time)."""
        self._closing.set()

    # ------------------------------------------------------------------ watcher

    def _watch(self, orphan: _Orphan) -> None:
        while not self._closing.is_set():
            try:
                orphan.process.wait(WATCH_INTERVAL)
                break
            except psutil.TimeoutExpired:
                continue
            except psutil.Error:
                break
        else:
            return  # MineControl is stopping: the orphan stays open in the database
        reason = StopReason.KILLED if orphan.forced else StopReason.ORPHAN_STOPPED
        try:
            with self.database.session() as session:
                ServerService(session, system_memory_mb=self.system_memory_mb).record_stop(
                    orphan.server_id, exit_code=None, reason=reason
                )
        except Exception:
            logger.exception("Could not record the stop of orphan %s", orphan.server_id)
        with self._lock:
            self._orphans.pop(orphan.server_id, None)
        orphan.exited.set()

    # ------------------------------------------------------------------ helpers

    def _get(self, server_id: str) -> _Orphan:
        orphan = self._orphans.get(server_id)
        if orphan is None:
            raise ConflictError("server_not_orphaned", "This server is not an orphan.")
        return orphan

    def _can_force(self, orphan: _Orphan) -> bool:
        if orphan.msmp is None:
            return True  # no graceful way exists (versions before 1.21.9)
        return (
            orphan.stop_requested_monotonic is not None
            and time.monotonic() - orphan.stop_requested_monotonic >= self.stop_timeout
        )

    def _info(self, orphan: _Orphan) -> OrphanInfo:
        return OrphanInfo(
            server_id=orphan.server_id,
            pid=orphan.pid,
            started_at=orphan.started_at,
            graceful_stop_available=orphan.msmp is not None,
            stop_requested_at=orphan.stop_requested_at,
            can_force_stop=self._can_force(orphan),
        )
