"""Automatic backups: when, and how many to keep (ADR 0018).

A server's schedule is an interval (1, 6, 12 or 24 h) and the number of
automatic backups to keep. Every minute, the scheduler backs up each server
whose last backup (of any kind) is older than its interval, but only if the
server ran since then: a stopped server gets one last backup, not one a day.
A running server is backed up live (``backup_live``); a starting, stopping or
orphaned one waits for the next minute. A failed attempt is not repeated
before ``RETRY_DELAY`` (or the interval, if shorter).

Manual backups and those made before a restore are never pruned.
"""

import logging
import threading
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from minecontrol.db.database import Database
from minecontrol.db.models import (
    BACKUP_INTERVALS_HOURS,
    MAX_BACKUPS_KEPT,
    Backup,
    BackupKind,
    BackupSchedule,
    EventLevel,
    Server,
    ServerRun,
)
from minecontrol.db.types import utc_now
from minecontrol.services.backup_live import ConsoleSaver
from minecontrol.services.backups import BackupManager
from minecontrol.services.errors import NotFoundError, RuleViolationError, ServiceError
from minecontrol.services.events import EventService
from minecontrol.services.lifecycle import Lifecycle, ServerStatus

logger = logging.getLogger(__name__)

TICK_SECONDS = 60.0
RETRY_DELAY = timedelta(hours=1)
DEFAULT_KEEP = 7


class ScheduleService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, server_id: str) -> BackupSchedule | None:
        if self.session.get(Server, server_id) is None:
            raise NotFoundError("server_not_found", "This server does not exist.")
        return self.session.get(BackupSchedule, server_id)

    def set(self, server_id: str, interval_hours: int | None, keep: int) -> BackupSchedule | None:
        """None: no automatic backups (those already made stay)."""
        server = self.session.get(Server, server_id)
        if server is None:
            raise NotFoundError("server_not_found", "This server does not exist.")
        if interval_hours is not None and interval_hours not in BACKUP_INTERVALS_HOURS:
            raise RuleViolationError(
                "invalid_backup_interval",
                f"Choose an interval of {', '.join(map(str, BACKUP_INTERVALS_HOURS))} hours.",
            )
        if not 1 <= keep <= MAX_BACKUPS_KEPT:
            raise RuleViolationError(
                "invalid_backup_keep", f"Keep between 1 and {MAX_BACKUPS_KEPT} backups."
            )
        schedule = self.session.get(BackupSchedule, server_id)
        if interval_hours is None:
            if schedule is not None:
                self.session.delete(schedule)
            message = f"Sauvegardes automatiques de « {server.name} » désactivées"
            schedule = None
        else:
            if schedule is None:
                schedule = BackupSchedule(server_id=server_id, interval_hours=0, keep=0)
                self.session.add(schedule)
            schedule.interval_hours = interval_hours
            schedule.keep = keep
            schedule.updated_at = utc_now()
            message = (
                f"Sauvegardes automatiques de « {server.name} » : toutes les "
                f"{interval_hours} h, {keep} gardée{'s' if keep > 1 else ''}"
            )
        EventService(self.session).record(EventLevel.INFO, "backup.schedule", message, server)
        self.session.commit()
        return schedule


class BackupScheduler:
    def __init__(
        self,
        database: Database,
        backups: BackupManager,
        lifecycle: Callable[[Session], Lifecycle],
        *,
        tick_seconds: float = TICK_SECONDS,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.database = database
        self.backups = backups
        self.lifecycle = lifecycle
        self.tick_seconds = tick_seconds
        self.clock = clock
        self._attempts: dict[str, datetime] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="backup-scheduler", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=10)

    def _loop(self) -> None:
        while not self._stop.wait(self.tick_seconds):
            try:
                self.tick()
            except Exception:  # never let the scheduler die
                logger.exception("Automatic backups: tick failed")

    def tick(self) -> list[str]:
        """Start the backups that are due; returns the servers started."""
        now = self.clock()
        started: list[str] = []
        with self.database.session() as session:
            for schedule in session.scalars(select(BackupSchedule)).all():
                try:
                    if self._due(session, schedule, now) and self._begin(session, schedule, now):
                        started.append(schedule.server_id)
                except ServiceError as exc:  # busy, just started or stopped: next minute
                    logger.info(
                        "Automatic backup of %s not started: %s", schedule.server_id, exc.code
                    )
        return started

    def _due(self, session: Session, schedule: BackupSchedule, now: datetime) -> bool:
        server_id = schedule.server_id
        interval = timedelta(hours=schedule.interval_hours)
        last = session.scalar(
            select(func.max(Backup.created_at)).where(Backup.server_id == server_id)
        )
        if last is not None and now - last < interval:
            return False
        attempt = self._attempts.get(server_id)
        if attempt is not None and now - attempt < min(interval, RETRY_DELAY):
            return False
        runs = select(ServerRun.id).where(ServerRun.server_id == server_id)
        if last is not None:  # ran since: still running, or stopped after it
            runs = runs.where(or_(ServerRun.stopped_at.is_(None), ServerRun.stopped_at > last))
        return session.scalar(runs.limit(1)) is not None

    def _begin(self, session: Session, schedule: BackupSchedule, now: datetime) -> bool:
        server_id = schedule.server_id
        lifecycle = self.lifecycle(session)
        if lifecycle.status(server_id).status not in (ServerStatus.STOPPED, ServerStatus.RUNNING):
            return False
        if self.backups.busy(server_id):
            return False
        server = lifecycle.servers.get(server_id)
        self._attempts[server_id] = now
        self.backups.start(
            server,
            BackupKind.AUTOMATIC,
            None,
            status=lambda: lifecycle.status(server_id).status,
            saver=ConsoleSaver(lifecycle.processes),
            keep=schedule.keep,
        )
        return True
