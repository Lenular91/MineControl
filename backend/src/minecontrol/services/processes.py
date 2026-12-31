"""Running Minecraft servers as independent Java processes (ADR 0002, 0010).

- **Start**: checks first (installed, EULA accepted, Java installed, memory,
  port free), then ``subprocess.Popen`` with an argument list (never a shell),
  isolated from the backend's console (a process group or session of its
  own) so a Ctrl+C or a reload never reaches Java. A run is
  recorded with the PID and the process creation time.
- **Output**: read by a thread and handed to the ``ConsoleHub`` (cleaned,
  numbered, last lines kept, live readers woken up); the server is *running*
  once it prints ``Done (…)!``, and the ``ready_listeners`` hear of it.
- **Stop**: ``stop`` on its standard input, the graceful way. A forced stop is
  only possible once a graceful stop has been waiting for ``stop_timeout``;
  the API asks the user to confirm it.
- **Exit**: a thread waits for the process, closes the run and records why it
  ended (asked, crashed, forced, MineControl stopping), then tells the
  ``exit_listeners`` (the crash restarter, ADR 0023) unless MineControl is
  closing.
- **Shutdown of MineControl**: every server gets ``stop`` and is waited for.
  A server that does not stop in time is left running, never killed: it is
  found as an orphan at next startup.
"""

import contextlib
import logging
import os
import re
import socket
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path

import httpx2
import psutil
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.core.system import ISOLATED
from minecontrol.db.database import Database
from minecontrol.db.models import EventLevel, InstallState, Server, ServerSoftware, StopReason
from minecontrol.db.types import utc_now
from minecontrol.services import gc_log
from minecontrol.services.catalog import VersionSummary
from minecontrol.services.console import ConsoleHub
from minecontrol.services.errors import ConflictError, RuleViolationError, ServiceError
from minecontrol.services.file_swap import is_pending
from minecontrol.services.forge_install import launch_file as forge_launch_file
from minecontrol.services.forge_install import uses_args_file
from minecontrol.services.java_runtimes import ManagedRuntime, RuntimeStore
from minecontrol.services.jvm_options import jvm_options
from minecontrol.services.log4shell import ensure_config, mitigation_for
from minecontrol.services.neoforge_install import args_file
from minecontrol.services.server_files import SERVER_JAR
from minecontrol.services.server_properties import (
    managed_properties,
    update_properties,
    write_eula,
)
from minecontrol.services.servers import ServerService
from minecontrol.services.vitals_setup import rcon_changes

logger = logging.getLogger(__name__)

READY = re.compile(r"Done \([^)]*\)!")
UTF8_PROPERTIES = (
    "-Dfile.encoding=UTF-8",
    "-Dstdout.encoding=UTF-8",
    "-Dstderr.encoding=UTF-8",
    "-Dstdin.encoding=UTF-8",
)
STOP_TIMEOUT_SECONDS = 60.0
# Paper loses a "stop" read on its very first tick (the command fails): said again
# until the process exits. A server already stopping ignores it.
STOP_RETRY_SECONDS = 3.0
READER_JOIN_SECONDS = 5.0


class ProcessState(StrEnum):
    STARTING = "starting"  # launched, not ready yet
    RUNNING = "running"  # printed "Done (…)!"
    STOPPING = "stopping"  # "stop" sent, waiting for the exit


@dataclass(frozen=True, slots=True)
class LaunchSpec:
    java: Path
    directory: Path
    memory_min_mb: int
    memory_max_mb: int
    jvm_args: tuple[str, ...]
    # What follows MineControl's own options: the jar, or NeoForge's or Forge's argument file.
    launch: tuple[str, ...] = ("-jar", SERVER_JAR, "nogui")


def launch_file(server: Server) -> str | None:
    """The file a start needs, relative to the server folder; None: not installed."""
    if server.software is ServerSoftware.NEOFORGE:
        return args_file(server.loader_version) if server.loader_version else None
    if server.software is ServerSoftware.FORGE:
        if not server.loader_version:
            return None
        return forge_launch_file(server.minecraft_version, server.loader_version)
    return SERVER_JAR


def _from_args_file(server: Server) -> bool:
    if server.software is ServerSoftware.NEOFORGE:
        return True
    return server.software is ServerSoftware.FORGE and uses_args_file(server.minecraft_version)


def launch_arguments(server: Server) -> tuple[str, ...]:
    """``-jar server.jar nogui``; for NeoForge (ADR 0026), the argument file its
    installer wrote (class path, main class, NeoForge's own arguments), read by
    Java itself; for Forge (ADR 0027), its argument file from Minecraft 1.17 on,
    its own jar (``-jar forge-<mc>-<build>.jar``) before. ``user_jvm_args.txt``
    is not used: memory and options are MineControl's, as for every server."""
    file = launch_file(server)
    if file is None:
        raise RuleViolationError("server_not_installed", "Install the server first.")
    if _from_args_file(server):
        return (f"@{file}", "nogui")
    return ("-jar", file, "nogui")


def java_command(spec: LaunchSpec) -> list[str]:
    return [
        str(spec.java),
        f"-Xms{spec.memory_min_mb}M",
        f"-Xmx{spec.memory_max_mb}M",
        *UTF8_PROPERTIES,
        *spec.jvm_args,
        *spec.launch,
    ]


@dataclass(frozen=True, slots=True)
class ProcessInfo:
    server_id: str
    state: ProcessState
    pid: int
    started_at: datetime
    ready_at: datetime | None
    stop_requested_at: datetime | None
    can_force_stop: bool  # a graceful stop has been waiting for too long


class _Managed:
    """A running server process and what MineControl knows about it."""

    def __init__(self, server_id: str, name: str, process: subprocess.Popen[bytes]) -> None:
        self.server_id = server_id
        self.name = name
        self.process = process
        self.state = ProcessState.STARTING
        self.started_at = utc_now()
        self.ready_at: datetime | None = None
        self.stop_requested_at: datetime | None = None
        self.stop_requested_monotonic: float | None = None
        self.stop_reason: StopReason | None = None
        self.restart = False
        self.reader: threading.Thread | None = None
        self.exited = threading.Event()


def port_available(port: int) -> bool:
    """True if a server could listen on ``port`` (all interfaces, like Minecraft)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name == "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:  # as Java does: connections of players who just left do not hold the port
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("", port))
        except OSError:
            return False  # in use, or in a range Windows reserves
    return True


def free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


class ProcessManager:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        runtimes: RuntimeStore,
        client: httpx2.Client,
        version_info: Callable[[str], VersionSummary],
        *,
        system_memory_mb: int,
        stop_timeout: float = STOP_TIMEOUT_SECONDS,
        command: Callable[[LaunchSpec], Sequence[str]] = java_command,
        available_memory_mb: Callable[[], int] = lambda: psutil.virtual_memory().available // 2**20,
        port_check: Callable[[int], bool] = port_available,
        console: ConsoleHub | None = None,
        diagnosed: Callable[[str], bool] = lambda _server_id: False,
    ) -> None:
        self.diagnosed = diagnosed  # whether to prepare what its diagnosis takes (ADR 0104)
        self.database = database
        self.layout = layout
        self.runtimes = runtimes
        self.client = client
        self.version_info = version_info
        self.system_memory_mb = system_memory_mb
        self.stop_timeout = stop_timeout
        self.stop_retry = STOP_RETRY_SECONDS
        self.command = command
        self.available_memory_mb = available_memory_mb
        self.port_check = port_check
        self.console = console if console is not None else ConsoleHub()
        self._lock = threading.Lock()
        self._starting: set[str] = set()
        self._servers: dict[str, _Managed] = {}
        self._closing = False
        # Called after an exit is recorded, from the waiting thread.
        self.exit_listeners: list[Callable[[str, StopReason], None]] = []
        # Called after a successful launch, from the starting thread.
        self.start_listeners: list[Callable[[str], None]] = []
        # Called once a server takes commands, from its console's thread: it must not wait.
        self.ready_listeners: list[Callable[[str], None]] = []
        # Told just before a launch, while the server's files are still free.
        self.launch_listeners: list[Callable[[str], None]] = []

    # ------------------------------------------------------------------ queries

    def info(self, server_id: str) -> ProcessInfo | None:
        with self._lock:
            managed = self._servers.get(server_id)
            return self._info(managed) if managed else None

    def all_info(self) -> dict[str, ProcessInfo]:
        with self._lock:
            return {key: self._info(managed) for key, managed in self._servers.items()}

    def output(self, server_id: str) -> list[str]:
        """The last lines of the server's current (or last) run."""
        return self.console.lines(server_id)

    # ------------------------------------------------------------------ actions

    def start(self, server_id: str) -> ProcessInfo:
        with self._lock:
            if self._closing:
                raise ConflictError("shutting_down", "MineControl is stopping.")
            if server_id in self._servers or server_id in self._starting:
                raise ConflictError("server_running", "This server is already running.")
            self._starting.add(server_id)
        try:
            self._tell(self.launch_listeners, server_id)
            managed = self._launch(server_id)
        finally:
            with self._lock:
                self._starting.discard(server_id)
        self._tell(self.start_listeners, server_id)
        with self._lock:
            return self._info(managed)

    @staticmethod
    def _tell(listeners: list[Callable[[str], None]], server_id: str) -> None:
        for listener in listeners:
            try:
                listener(server_id)
            except Exception:
                logger.exception("A listener failed for server %s", server_id)

    def stop(self, server_id: str, *, restart: bool = False) -> ProcessInfo:
        """Graceful stop: ``stop`` on the server's standard input."""
        with self._lock:
            managed = self._get(server_id)
            managed.restart = managed.restart or restart
            if managed.state is not ProcessState.STOPPING:
                self._send_stop(managed, StopReason.REQUESTED)
            return self._info(managed)

    def restart(self, server_id: str) -> ProcessInfo:
        """Stop gracefully, then start again once the process has exited."""
        return self.stop(server_id, restart=True)

    def force_stop(self, server_id: str) -> ProcessInfo:
        """Last resort (confirmed by the user): only after a graceful stop timed out."""
        with self._lock:
            managed = self._get(server_id)
            if not self._can_force(managed):
                raise ConflictError(
                    "graceful_stop_pending",
                    "Ask for a normal stop first and wait for it to time out.",
                )
            managed.stop_reason = StopReason.KILLED
            managed.restart = False
            managed.process.kill()
            return self._info(managed)

    def send_command(self, server_id: str, command: str) -> None:
        """One console line (already validated) on the server's standard input.

        It is echoed in the console as ``> command``, since Minecraft does not
        repeat what it reads.
        """
        with self._lock:
            managed = self._get(server_id)
            if managed.state is ProcessState.STOPPING:
                raise ConflictError("server_stopping", "This server is stopping.")
            stdin = managed.process.stdin
            try:
                if stdin is None:  # pragma: no cover - always piped
                    raise OSError("no standard input")
                stdin.write(command.encode("utf-8") + b"\n")
                stdin.flush()
            except OSError as exc:
                raise ConflictError("server_not_running", "This server is not running.") from exc
        self.console.append(server_id, f"> {command}")

    def shutdown(self, timeout: float | None = None) -> None:
        """MineControl is stopping: stop every server and wait for them (ADR 0002)."""
        with self._lock:
            self._closing = True
            servers = list(self._servers.values())
            for managed in servers:
                managed.restart = False
                if managed.state is not ProcessState.STOPPING:
                    self._send_stop(managed, StopReason.BACKEND_SHUTDOWN)
                elif managed.stop_reason is StopReason.REQUESTED:
                    managed.stop_reason = StopReason.BACKEND_SHUTDOWN
        deadline = time.monotonic() + (self.stop_timeout if timeout is None else timeout)
        for managed in servers:
            if not managed.exited.wait(max(0.0, deadline - time.monotonic())):
                logger.warning(
                    "Server %s did not stop in time; left running (orphan at next startup)",
                    managed.server_id,
                )

    # ------------------------------------------------------------------ launch

    def _session_service(self, session: Session) -> ServerService:
        return ServerService(session, system_memory_mb=self.system_memory_mb)

    def _launch(self, server_id: str) -> _Managed:
        with self.database.session() as session:
            service = self._session_service(session)
            server = service.get(server_id)
            self._check_startable(service, server)
            runtime = self._runtime(server)
            directory = self.layout.server_dir(server.id)
            secret = service.ensure_msmp_secret(server.id)
            spec = self._prepare(server, directory, runtime, secret)
            name = server.name

        try:
            process = subprocess.Popen(  # noqa: S603 - argument list, no shell
                list(self.command(spec)),
                cwd=directory,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=ISOLATED,
                start_new_session=True,
            )
        except OSError as exc:
            logger.warning("Could not launch server %s: %s", server_id, exc)
            raise ConflictError("start_failed", "Java could not be launched.") from exc
        try:
            created = psutil.Process(process.pid).create_time()
        except psutil.Error:
            created = time.time()  # exited already: the waiter closes the run
        managed = _Managed(server_id, name, process)
        try:
            with self.database.session() as session:
                self._session_service(session).record_start(
                    server_id, pid=process.pid, process_created_at=created
                )
        except Exception:
            # Without a recorded run the process would be invisible: stop it now.
            self._abandon(process)
            raise
        with self._lock:
            self._servers[server_id] = managed
        self.console.begin(server_id)
        managed.reader = threading.Thread(
            target=self._read, args=(managed,), name=f"server-out-{server_id[:8]}", daemon=True
        )
        managed.reader.start()
        threading.Thread(
            target=self._wait, args=(managed,), name=f"server-wait-{server_id[:8]}", daemon=True
        ).start()
        logger.info("Started server %s (pid %s)", server_id, process.pid)
        return managed

    def _check_startable(self, service: ServerService, server: Server) -> None:
        if service.open_run(server.id) is not None:
            raise ConflictError("server_running", "This server is already running.")
        directory = self.layout.server_dir(server.id)
        if is_pending(directory):
            raise ConflictError(
                "update_unfinished",
                "The last update was cut and could not be ended yet: a file is in use.",
            )
        file = launch_file(server)
        if (
            server.install_state is not InstallState.INSTALLED
            or file is None
            or not (directory / file).is_file()
        ):
            raise RuleViolationError("server_not_installed", "Install the server first.")
        if server.eula_accepted_at is None:
            raise RuleViolationError(
                "eula_not_accepted", "Accept the Minecraft EULA before starting the server."
            )
        if self.available_memory_mb() < server.memory_min_mb:
            raise RuleViolationError(
                "not_enough_memory", "Not enough free memory to start this server."
            )
        if not self.port_check(server.port):
            raise ConflictError(
                "port_unavailable", f"Port {server.port} is used or reserved by the system."
            )

    def _runtime(self, server: Server) -> ManagedRuntime:
        matching = [
            runtime for runtime in self.runtimes.list() if runtime.major == server.java_major
        ]
        if not matching:
            raise RuleViolationError(
                "java_not_installed", f"Install Java {server.java_major} first."
            )
        return max(matching, key=lambda runtime: runtime.installed_at)

    def _prepare(
        self, server: Server, directory: Path, runtime: ManagedRuntime, secret: str
    ) -> LaunchSpec:
        """Bring the folder in line with the configuration, right before starting."""
        jvm_args = jvm_options(server.jvm_profile, server.memory_max_mb)
        mitigation = mitigation_for(server.software, self.version_info(server.minecraft_version))
        if mitigation is not None:
            ensure_config(self.client, mitigation, directory)
            jvm_args = (*jvm_args, *mitigation.jvm_args)
        diagnosed = self.diagnosed(server.id)
        if diagnosed:
            jvm_args = (*jvm_args, *gc_log.prepare(directory, runtime.major))
        rcon, gone = rcon_changes(
            directory, server.software, free_loopback_port(), wanted=diagnosed
        )
        update_properties(
            directory,
            {
                **managed_properties(server),
                # Management protocol (1.21.9+; ignored by older versions):
                # local only, random secret, no TLS since nothing leaves the machine.
                "management-server-enabled": "true",
                "management-server-host": "127.0.0.1",
                "management-server-port": str(free_loopback_port()),
                "management-server-secret": secret,
                "management-server-tls-enabled": "false",
                **rcon,
            },
            remove=gone,
        )
        write_eula(directory)  # accepted: checked above
        return LaunchSpec(
            java=runtime.java_exe,
            directory=directory,
            memory_min_mb=server.memory_min_mb,
            memory_max_mb=server.memory_max_mb,
            jvm_args=jvm_args,
            launch=launch_arguments(server),
        )

    @staticmethod
    def _abandon(process: subprocess.Popen[bytes]) -> None:
        try:
            process.kill()
            process.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            logger.exception("Could not stop an unrecorded server process %s", process.pid)

    # ------------------------------------------------------------------ threads

    def _read(self, managed: _Managed) -> None:
        stdout = managed.process.stdout
        if stdout is None:  # pragma: no cover - always piped
            return
        for raw in stdout:
            line = self.console.append(
                managed.server_id, raw.decode("utf-8", errors="replace").rstrip("\r\n")
            ).text
            with self._lock:
                if managed.state is ProcessState.STARTING and READY.search(line):
                    managed.state = ProcessState.RUNNING
                    managed.ready_at = utc_now()
                    ready = True
                else:
                    ready = False
            if ready:
                self._record_ready(managed)
                self._tell(self.ready_listeners, managed.server_id)

    def _record_ready(self, managed: _Managed) -> None:
        try:
            with self.database.session() as session:
                service = self._session_service(session)
                server = service.get(managed.server_id)
                service.events.record(
                    EventLevel.INFO, "server.ready", f"Serveur « {server.name} » prêt", server
                )
                session.commit()
        except Exception:
            logger.exception("Could not record that server %s is ready", managed.server_id)

    def _exit_code(self, managed: _Managed) -> int:
        """Wait for the exit, asking again for a stop already requested."""
        while True:
            try:
                return managed.process.wait(self.stop_retry)
            except subprocess.TimeoutExpired:
                with self._lock:
                    if managed.state is ProcessState.STOPPING:
                        self._write_stop(managed)

    def _wait(self, managed: _Managed) -> None:
        exit_code = self._exit_code(managed)
        if managed.reader is not None:
            managed.reader.join(READER_JOIN_SECONDS)
        self.console.end(managed.server_id)
        for pipe in (managed.process.stdin, managed.process.stdout):
            if pipe is not None:
                with contextlib.suppress(OSError):  # already broken: nothing to release
                    pipe.close()
        with self._lock:
            reason = managed.stop_reason
            if reason is None:  # nobody asked: "stop" typed in its console, or a crash
                reason = StopReason.REQUESTED if exit_code == 0 else StopReason.CRASHED
        # Database first, memory second: once a server is gone from memory, its
        # run is closed (nobody sees "stopped" with an open run).
        try:
            with self.database.session() as session:
                self._session_service(session).record_stop(
                    managed.server_id, exit_code=exit_code, reason=reason
                )
        except Exception:
            logger.exception("Could not record the stop of server %s", managed.server_id)
        with self._lock:
            restart = managed.restart and reason is StopReason.REQUESTED and not self._closing
            closing = self._closing
            del self._servers[managed.server_id]
        managed.exited.set()
        logger.info("Server %s exited with %s (%s)", managed.server_id, exit_code, reason)
        if not closing:
            for listener in self.exit_listeners:
                try:
                    listener(managed.server_id, reason)
                except Exception:
                    logger.exception("An exit listener failed for server %s", managed.server_id)
        if restart:
            try:
                self.start(managed.server_id)
            except Exception as exc:
                logger.warning("Restart of server %s failed: %s", managed.server_id, exc)
                self._record_restart_failure(managed.server_id, exc)

    def _record_restart_failure(self, server_id: str, exc: Exception) -> None:
        try:
            with self.database.session() as session:
                service = self._session_service(session)
                server = service.get(server_id)
                code = exc.code if isinstance(exc, ServiceError) else "start_failed"
                service.events.record(
                    EventLevel.ERROR,
                    "server.restart_failed",
                    f"Redémarrage de « {server.name} » impossible ({code})",
                    server,
                )
                session.commit()
        except Exception:
            logger.exception("Could not record the failed restart of %s", server_id)

    # ------------------------------------------------------------------ helpers

    def _get(self, server_id: str) -> _Managed:
        managed = self._servers.get(server_id)
        if managed is None:
            raise ConflictError("server_not_running", "This server is not running.")
        return managed

    def _send_stop(self, managed: _Managed, reason: StopReason) -> None:
        """Called with the lock held."""
        managed.state = ProcessState.STOPPING
        managed.stop_reason = reason
        managed.stop_requested_at = utc_now()
        managed.stop_requested_monotonic = time.monotonic()
        self._write_stop(managed)

    def _write_stop(self, managed: _Managed) -> None:
        stdin = managed.process.stdin
        try:
            if stdin is None:  # pragma: no cover - always piped
                raise OSError("no standard input")
            stdin.write(b"stop\n")
            stdin.flush()
        except OSError:
            logger.warning("Could not send stop to server %s", managed.server_id)

    def _can_force(self, managed: _Managed) -> bool:
        return (
            managed.state is ProcessState.STOPPING
            and managed.stop_requested_monotonic is not None
            and time.monotonic() - managed.stop_requested_monotonic >= self.stop_timeout
        )

    def _info(self, managed: _Managed) -> ProcessInfo:
        return ProcessInfo(
            server_id=managed.server_id,
            state=managed.state,
            pid=managed.process.pid,
            started_at=managed.started_at,
            ready_at=managed.ready_at,
            stop_requested_at=managed.stop_requested_at,
            can_force_stop=self._can_force(managed),
        )
