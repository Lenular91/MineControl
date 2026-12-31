"""What is wrong with a server, or soon will be, and what is installed on it (ADR 0104).

Only facts that MineControl reads: files, its own database, the last measures. Nothing is
asked to the server.
"""

import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.db.models import (
    InstallState,
    MinigamesUpdate,
    Server,
    ServerRun,
    ServerSlowdown,
    StopReason,
    UpdateOutcome,
)
from minecontrol.services.file_swap import is_pending
from minecontrol.services.minigames import (
    current_datapack,
    installed_arenas,
    installed_revision,
    minigames_bundle,
    previous_version,
)
from minecontrol.services.plugins import AddonKind, PluginInfo, list_plugins
from minecontrol.services.vitals import Reading

RECENT_CRASHES = timedelta(hours=24)
RECENT_SLOWDOWNS = timedelta(hours=1)
MANY_SLOWDOWNS = 3
LONG_PAUSE_MS = 200.0  # four ticks at once
FULL_HEAP = 0.9  # right after a cleaning
LOW_DISK_BYTES = 2 * 2**30


class AnomalyCode(StrEnum):
    UPDATE_UNFINISHED = "update_unfinished"
    FAILED_AFTER_UPDATE = "failed_after_update"
    POINTS_PAUSED = "points_paused"
    PLUGIN_MISSING = "plugin_missing"
    CRASHES = "crashes"
    DISK_LOW = "disk_low"
    HEAP_FULL = "heap_full"
    SLOWDOWNS = "slowdowns"
    LONG_PAUSES = "long_pauses"
    UPDATE_UNDONE = "update_undone"
    MINIGAMES_OUTDATED = "minigames_outdated"


class AnomalySeverity(StrEnum):
    CRITICAL = "critical"  # something does not work
    WARNING = "warning"
    INFO = "info"


_SEVERITIES = {
    AnomalyCode.UPDATE_UNFINISHED: AnomalySeverity.CRITICAL,
    AnomalyCode.FAILED_AFTER_UPDATE: AnomalySeverity.CRITICAL,
    AnomalyCode.POINTS_PAUSED: AnomalySeverity.CRITICAL,
    AnomalyCode.PLUGIN_MISSING: AnomalySeverity.CRITICAL,
    AnomalyCode.MINIGAMES_OUTDATED: AnomalySeverity.INFO,
}


@dataclass(frozen=True, slots=True)
class Anomaly:
    code: AnomalyCode
    number: float | None = None  # how many, or how much
    names: list[str] = field(default_factory=list)

    @property
    def severity(self) -> AnomalySeverity:
        return _SEVERITIES.get(self.code, AnomalySeverity.WARNING)


@dataclass(frozen=True, slots=True)
class Checks:
    anomalies: list[Anomaly]  # the worst first
    minigames_installed: int | None  # None: not a server of minigames
    minigames_available: int | None
    plugins: list[PluginInfo]


class VitalsChecks:
    def __init__(
        self,
        session: Session,
        layout: DataLayout,
        now: Callable[[], datetime],
        free_space: Callable[[Path], int] = lambda path: shutil.disk_usage(path).free,
    ) -> None:
        self.session = session
        self.layout = layout
        self.now = now
        self.free_space = free_space

    def read(self, server: Server, kind: AddonKind | None, reading: Reading | None) -> Checks:
        directory = self.layout.server_dir(server.id)
        if server.install_state is not InstallState.INSTALLED or not directory.is_dir():
            return Checks([], None, None, [])
        plugins = [] if kind is None else list_plugins(directory, kind)
        installed = available = None
        found: list[Anomaly] = []
        if server.minigames:
            installed = installed_revision(current_datapack(directory))
            available = minigames_bundle().revision
            found += self._minigames(server.id, directory, installed, available)
        found += self._server(server, directory, plugins)
        found += self._measures(server, reading)
        order = [*AnomalyCode]
        severities = [*AnomalySeverity]
        found.sort(key=lambda a: (severities.index(a.severity), order.index(a.code)))
        return Checks(found, installed, available, plugins)

    def _minigames(
        self, server_id: str, directory: Path, installed: int, available: int
    ) -> list[Anomaly]:
        if is_pending(directory):
            return [Anomaly(AnomalyCode.UPDATE_UNFINISHED)]  # the rest means nothing yet
        found = []
        if installed_arenas(directory) is None:
            found.append(Anomaly(AnomalyCode.POINTS_PAUSED))
        if installed < available:
            found.append(Anomaly(AnomalyCode.MINIGAMES_OUTDATED, available))
        query = select(MinigamesUpdate).where(MinigamesUpdate.server_id == server_id)
        update = self.session.scalars(query.order_by(MinigamesUpdate.started_at.desc())).first()
        if update is None:
            return found
        if update.outcome in (UpdateOutcome.UNDONE, UpdateOutcome.RECOVERED_UNDONE):
            found.append(Anomaly(AnomalyCode.UPDATE_UNDONE, update.to_revision))
            return found
        run = self._last_run(server_id)
        previous = previous_version(directory)
        if (
            run is not None
            and run.stop_reason is StopReason.CRASHED
            and run.started_at >= update.ended_at
            and previous is not None
            and previous[2] != installed
        ):
            found.append(Anomaly(AnomalyCode.FAILED_AFTER_UPDATE, previous[2]))
        return found

    def _last_run(self, server_id: str) -> ServerRun | None:
        query = select(ServerRun).where(ServerRun.server_id == server_id)
        return self.session.scalars(query.order_by(ServerRun.id.desc())).first()

    def _server(self, server: Server, directory: Path, plugins: list[PluginInfo]) -> list[Anomaly]:
        found = []
        there = {plugin.file_name.removesuffix(".disabled") for plugin in plugins}
        gone = [row.project_name for row in server.installed_plugins if row.file_name not in there]
        if gone:
            found.append(Anomaly(AnomalyCode.PLUGIN_MISSING, len(gone), sorted(gone)))
        crashes = self.session.scalar(
            select(func.count(ServerRun.id)).where(
                ServerRun.server_id == server.id,
                ServerRun.stop_reason == StopReason.CRASHED,
                ServerRun.stopped_at >= self.now() - RECENT_CRASHES,
            )
        )
        if crashes:
            found.append(Anomaly(AnomalyCode.CRASHES, crashes))
        try:
            free = self.free_space(directory)
        except OSError:
            free = None
        if free is not None and free < LOW_DISK_BYTES:
            found.append(Anomaly(AnomalyCode.DISK_LOW, free))
        return found

    def _measures(self, server: Server, reading: Reading | None) -> list[Anomaly]:
        if reading is None:
            return []
        found = []
        slowdowns = self.session.scalar(
            select(func.count(ServerSlowdown.id)).where(
                ServerSlowdown.server_id == server.id,
                ServerSlowdown.ended_at >= self.now() - RECENT_SLOWDOWNS,
            )
        )
        if slowdowns and slowdowns >= MANY_SLOWDOWNS:
            found.append(Anomaly(AnomalyCode.SLOWDOWNS, slowdowns))
        gc = reading.gc
        if gc is not None:
            if (gc.recent_longest_ms or 0) >= LONG_PAUSE_MS:
                found.append(Anomaly(AnomalyCode.LONG_PAUSES, gc.recent_longest_ms))
            ceiling = server.memory_max_mb * 2**20
            if gc.last is not None and gc.last.after >= FULL_HEAP * ceiling:
                found.append(Anomaly(AnomalyCode.HEAP_FULL, gc.last.after))
        return found
