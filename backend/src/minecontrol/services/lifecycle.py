"""A server's real state and the actions on it, whoever runs its process.

A server's process is either managed by MineControl (``ProcessManager``) or an
orphan left by a crash (``OrphanManager``). This module gives one view of both
and sends each action to the right one:

- start and restart: only for servers MineControl can drive (not orphans);
- stop: ``stop`` on the console, or MSMP for an orphan;
- forced stop: confirmed by repeating the server's name, and only when the
  managers allow it (no graceful way, or a graceful stop timed out);
- console commands: only for servers MineControl started (an orphan's
  standard input is gone); ``stop`` becomes a graceful stop. Commands built
  by MineControl (player actions, ADR 0017) also need a running server.
"""

from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING

from minecontrol.db.models import ConsoleCommand
from minecontrol.services.console_commands import ConsoleHistory, is_stop, normalize
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.metrics import MetricSample, MetricsSampler
from minecontrol.services.orphans import OrphanManager
from minecontrol.services.players import Players
from minecontrol.services.processes import ProcessManager
from minecontrol.services.servers import ServerService

if TYPE_CHECKING:  # backups and crash restarts need this module
    from minecontrol.services.backups import BackupManager
    from minecontrol.services.crash_restarts import CrashRestarter
    from minecontrol.services.daily_restarts import DailyRestarts


class ServerStatus(StrEnum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ORPHANED = "orphaned"  # still running after a MineControl crash


@dataclass(frozen=True, slots=True)
class LiveMetrics:
    sample: MetricSample
    players: Players | None


@dataclass(frozen=True, slots=True)
class ProcessView:
    pid: int
    started_at: datetime
    ready_at: datetime | None
    stop_requested_at: datetime | None
    can_force_stop: bool
    graceful_stop_available: bool
    metrics: LiveMetrics | None = None  # the last sample of this very process


@dataclass(frozen=True, slots=True)
class PendingRestart:
    """A crashed server MineControl will start again (ADR 0023)."""

    at: datetime
    attempt: int  # 1 to max_attempts
    max_attempts: int


@dataclass(frozen=True, slots=True)
class StatusView:
    status: ServerStatus
    process: ProcessView | None
    crash_restart: PendingRestart | None = None  # only while stopped
    scheduled_restart_at: datetime | None = None  # daily restart, players warned
    crash_restart_abandoned: bool = False  # too many crashes; only while stopped

    @property
    def active(self) -> bool:
        return self.status is not ServerStatus.STOPPED


STOPPED = StatusView(ServerStatus.STOPPED, None)


@dataclass(frozen=True, slots=True)
class CommandOutcome:
    command: ConsoleCommand
    stopping: bool  # "stop" typed: handled as a graceful stop
    view: StatusView


class Lifecycle:
    def __init__(
        self,
        servers: ServerService,
        processes: ProcessManager,
        orphans: OrphanManager,
        metrics: MetricsSampler | None = None,
        backups: "BackupManager | None" = None,
        restarts: "CrashRestarter | None" = None,
        daily: "DailyRestarts | None" = None,
    ) -> None:
        self.servers = servers
        self.processes = processes
        self.orphans = orphans
        self.metrics = metrics
        self.backups = backups
        self.restarts = restarts
        self.daily = daily

    # ------------------------------------------------------------------ state

    def status(self, server_id: str) -> StatusView:
        orphan = self.orphans.info(server_id)
        if orphan is not None:
            return StatusView(
                ServerStatus.ORPHANED,
                ProcessView(
                    pid=orphan.pid,
                    started_at=orphan.started_at,
                    ready_at=None,
                    stop_requested_at=orphan.stop_requested_at,
                    can_force_stop=orphan.can_force_stop,
                    graceful_stop_available=orphan.graceful_stop_available,
                    metrics=self._live(server_id, orphan.pid),
                ),
            )
        process = self.processes.info(server_id)
        if process is not None:
            return StatusView(
                ServerStatus(process.state.value),
                ProcessView(
                    pid=process.pid,
                    started_at=process.started_at,
                    ready_at=process.ready_at,
                    stop_requested_at=process.stop_requested_at,
                    can_force_stop=process.can_force_stop,
                    graceful_stop_available=True,
                    metrics=self._live(server_id, process.pid),
                ),
                scheduled_restart_at=self.daily.countdown(server_id) if self.daily else None,
            )
        if self.servers.open_run(server_id) is not None:
            # A start or an exit being recorded right now: report it as starting
            # rather than stopped, so nobody acts on a server that has a process.
            return StatusView(ServerStatus.STARTING, None)
        if self.restarts is None:
            return STOPPED
        pending = self.restarts.pending(server_id)
        abandoned = self.restarts.abandoned(server_id)
        if pending is None and not abandoned:
            return STOPPED
        return StatusView(ServerStatus.STOPPED, None, pending, crash_restart_abandoned=abandoned)

    def _live(self, server_id: str, pid: int) -> LiveMetrics | None:
        if self.metrics is None:
            return None
        sample = self.metrics.latest(server_id, pid=pid)
        if sample is None:
            return None
        return LiveMetrics(sample, self.metrics.players(server_id, pid=pid))

    def all_status(self) -> dict[str, StatusView]:
        return {server.id: self.status(server.id) for server in self.servers.list()}

    # ------------------------------------------------------------------ actions

    def start(self, server_id: str) -> StatusView:
        self.servers.get(server_id)
        self._refuse_orphan(server_id)
        with self._no_backup(server_id):
            self.processes.start(server_id)
        if self.restarts is not None:
            self.restarts.forget(server_id)
        return self.status(server_id)

    def stop(self, server_id: str) -> StatusView:
        self.servers.get(server_id)
        if self.orphans.info(server_id) is not None:
            self.orphans.stop(server_id)
        else:
            self.processes.stop(server_id)
        return self.status(server_id)

    def restart(self, server_id: str) -> StatusView:
        self.servers.get(server_id)
        self._refuse_orphan(server_id)
        if self.processes.info(server_id) is None:
            with self._no_backup(server_id):
                self.processes.start(server_id)
            if self.restarts is not None:
                self.restarts.forget(server_id)
        else:
            self.processes.restart(server_id)
        return self.status(server_id)

    def force_stop(self, server_id: str, *, confirm_name: str) -> StatusView:
        """Last resort, which may lose the last minutes of play: confirmed by the name."""
        server = self.servers.get(server_id)
        if confirm_name.strip().casefold() != server.name.casefold():
            raise RuleViolationError(
                "confirmation_mismatch", "Type the server name to confirm the forced stop."
            )
        if self.orphans.info(server_id) is not None:
            self.orphans.force_stop(server_id)
        else:
            self.processes.force_stop(server_id)
        return self.status(server_id)

    def send_command(self, server_id: str, command: str) -> CommandOutcome:
        """Validated, sent to the server's console, then kept in its history."""
        self.servers.get(server_id)
        text = normalize(command)
        self._refuse_no_console(server_id)
        stopping = is_stop(text)
        if stopping:
            self.processes.stop(server_id)
        else:
            self.processes.send_command(server_id, text)
        entry = ConsoleHistory(self.servers.session).record(server_id, text)
        return CommandOutcome(entry, stopping, self.status(server_id))

    def send_internal(self, server_id: str, command: str) -> None:
        """A command built by MineControl itself (already safe), for a server
        that is up: echoed in the console, but kept out of the user's history."""
        self.servers.get(server_id)
        self._refuse_no_console(server_id)
        status = self.status(server_id).status
        if status is ServerStatus.STOPPING:
            raise ConflictError("server_stopping", "This server is stopping.")
        if status is not ServerStatus.RUNNING:
            raise ConflictError("server_not_running", "This server is not running yet.")
        self.processes.send_command(server_id, command)

    def _no_backup(self, server_id: str) -> AbstractContextManager[None]:
        """A server is never started while its folder is being backed up."""
        return nullcontext() if self.backups is None else self.backups.exclusive(server_id)

    def _refuse_no_console(self, server_id: str) -> None:
        if self.orphans.info(server_id) is not None:
            raise ConflictError(
                "console_unavailable",
                "This server outlived a MineControl crash: its console is no longer connected.",
            )

    def _refuse_orphan(self, server_id: str) -> None:
        if self.orphans.info(server_id) is not None:
            raise ConflictError(
                "server_orphaned",
                "This server is still running from before MineControl restarted: stop it first.",
            )
