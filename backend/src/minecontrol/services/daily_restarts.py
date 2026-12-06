"""Restarting a server every day at the time the user chose (ADR 0023).

- The time is read on the PC's clock (local time), each tick, from the
  server's ``daily_restart_minute``: turning it off or changing it applies at
  once, a countdown included.
- Only a server that is running (ready) is restarted; a stopped one is left
  stopped, an orphan cannot be restarted.
- Players are warned in the chat (``say``) 5 min, 1 min, 30 s and 10 s before.
  A server that comes up during the countdown gets one warning, with the time
  actually left.
- At the time, a graceful restart, like the "Redémarrer" button. A backup in
  progress, or a server starting or stopping, delays it; past ``GIVE_UP``
  the day is skipped and the event says so.
- Once a day at most, a clock change included. A time missed (MineControl
  closed, PC asleep) is not caught up: the restart happens only if MineControl
  sees the time come, within ``MISSED``.
"""

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from minecontrol.db.database import Database
from minecontrol.db.models import EventLevel, Server
from minecontrol.services.errors import ServiceError
from minecontrol.services.events import EventService
from minecontrol.services.lifecycle import Lifecycle, ServerStatus

logger = logging.getLogger(__name__)

TICK_SECONDS = 1.0
WARNINGS = (300, 60, 30, 10)  # seconds before the restart
MISSED = timedelta(seconds=90)  # first seen later than this after the time: skipped
GIVE_UP = timedelta(minutes=30)  # still not possible this long after: skipped


def warning_text(seconds_left: float) -> str:
    """The time actually left: a server up mid-countdown is told the truth."""
    seconds = max(1, round(seconds_left))
    if seconds >= 60:
        minutes = round(seconds / 60)
        return f"Redémarrage du serveur dans {minutes} minute{'s' if minutes > 1 else ''}."
    return f"Redémarrage du serveur dans {seconds} seconde{'s' if seconds > 1 else ''}."


def local_now() -> datetime:
    return datetime.now().astimezone()


def _at(day: date, minute: int) -> datetime:
    """That day at that time of the PC's clock, as an aware datetime."""
    return datetime.combine(day, time(minute // 60, minute % 60)).astimezone()


@dataclass(slots=True)
class _Day:
    """One server's restart of one day."""

    at: datetime
    warned: set[int]
    waiting: bool = False  # due, but delayed (backup, starting, stopping)


class DailyRestarts:
    def __init__(
        self,
        database: Database,
        lifecycle: Callable[[Session], Lifecycle],
        *,
        clock: Callable[[], datetime] = local_now,
        tick_seconds: float = TICK_SECONDS,
    ) -> None:
        self.database = database
        self.lifecycle = lifecycle
        self.clock = clock
        self.tick_seconds = tick_seconds
        self._lock = threading.Lock()
        self._days: dict[tuple[str, date], _Day] = {}
        self._done: set[tuple[str, date]] = set()
        self._countdowns: dict[str, datetime] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def countdown(self, server_id: str) -> datetime | None:
        """When a running server will restart, once players were warned."""
        with self._lock:
            return self._countdowns.get(server_id)

    # ------------------------------------------------------------------ thread

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="daily-restarts", daemon=True)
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
                logger.exception("Daily restarts: tick failed")

    # ------------------------------------------------------------------ tick

    def tick(self) -> None:
        now = self.clock()
        countdowns: dict[str, datetime] = {}
        with self.database.session() as session:
            lifecycle = self.lifecycle(session)
            servers = session.scalars(
                select(Server).where(Server.daily_restart_minute.is_not(None))
            ).all()
            for server in servers:
                minute = server.daily_restart_minute
                if minute is None:  # pragma: no cover - filtered by the query
                    continue
                try:
                    at = self._handle(session, lifecycle, server, minute, now)
                except Exception:
                    session.rollback()
                    logger.exception("Daily restart of %s failed", server.id)
                    continue
                if at is not None:
                    countdowns[server.id] = at
        with self._lock:
            self._countdowns = countdowns
            # Days long gone are forgotten.
            oldest = now.date() - timedelta(days=2)
            self._done = {key for key in self._done if key[1] >= oldest}
            self._days = {key: day for key, day in self._days.items() if key[1] >= oldest}

    def _handle(
        self, session: Session, lifecycle: Lifecycle, server: Server, minute: int, now: datetime
    ) -> datetime | None:
        """Warn or restart; returns the restart time while a countdown runs."""
        # Today's time, or tomorrow's when its countdown starts before midnight.
        for day in (now.date(), now.date() + timedelta(days=1)):
            key = (server.id, day)
            if key in self._done:
                continue
            at = _at(day, minute)
            if at - timedelta(seconds=WARNINGS[0]) <= now < at:
                return self._warn(lifecycle, server, key, at, now)
            if at <= now:
                self._restart(session, lifecycle, server, key, at, now)
        return None

    def _warn(
        self,
        lifecycle: Lifecycle,
        server: Server,
        key: tuple[str, date],
        at: datetime,
        now: datetime,
    ) -> datetime | None:
        if lifecycle.status(server.id).status is not ServerStatus.RUNNING:
            return None
        day = self._days.setdefault(key, _Day(at, set()))
        left = (at - now).total_seconds()
        crossed = [seconds for seconds in WARNINGS if seconds >= left and seconds not in day.warned]
        if crossed:
            day.warned.update(crossed)
            try:  # only the latest: a server up mid-countdown is not flooded
                lifecycle.send_internal(server.id, f"say {warning_text(left)}")
            except ServiceError as exc:
                logger.info("Restart warning for %s not sent: %s", server.id, exc.code)
        return at

    def _restart(
        self,
        session: Session,
        lifecycle: Lifecycle,
        server: Server,
        key: tuple[str, date],
        at: datetime,
        now: datetime,
    ) -> None:
        day = self._days.get(key)
        seen_in_time = (day is not None and (day.warned or day.waiting)) or now - at < MISSED
        if not seen_in_time:
            self._done.add(key)  # missed: not caught up
            return
        status = lifecycle.status(server.id).status
        if status in (ServerStatus.STOPPED, ServerStatus.ORPHANED):
            self._done.add(key)  # nothing to restart
            return
        busy = lifecycle.backups is not None and lifecycle.backups.busy(server.id)
        if status is not ServerStatus.RUNNING or busy:
            if now - at >= GIVE_UP:
                self._done.add(key)
                self._record(
                    session,
                    server,
                    EventLevel.WARNING,
                    "server.daily_restart_skipped",
                    f"Redémarrage programmé de « {server.name} » annulé aujourd'hui : "
                    "le serveur était occupé",
                )
            else:
                self._days.setdefault(key, _Day(at, set())).waiting = True
            return
        self._done.add(key)
        name = server.name
        try:
            lifecycle.restart(server.id)
        except ServiceError as exc:
            self._record(
                session,
                server,
                EventLevel.ERROR,
                "server.daily_restart_failed",
                f"Redémarrage programmé de « {name} » impossible ({exc.code})",
            )
            return
        self._record(
            session,
            server,
            EventLevel.INFO,
            "server.daily_restart",
            f"Redémarrage programmé de « {name} »",
        )

    @staticmethod
    def _record(session: Session, server: Server, level: EventLevel, kind: str, text: str) -> None:
        # The restart may have been written by another session meanwhile: read
        # again before writing, or SQLite refuses a write based on an older read.
        session.rollback()
        EventService(session).record(level, kind, text, server)
        session.commit()
