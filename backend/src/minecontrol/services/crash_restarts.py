"""Starting a crashed server again, when the user asked for it (ADR 0023).

- Only a crash counts: the process exited on its own with an error. A stop
  asked by the user (button, ``stop`` in the console), a forced stop or
  MineControl closing never leads to a restart.
- Only for servers whose ``restart_on_crash`` is on, read at the crash and
  again when the restart is due.
- At most ``MAX_RESTARTS`` restarts in ``WINDOW_SECONDS``, after a wait that
  grows (``DELAYS``). One more crash in that window: MineControl gives up and
  says so; a server crashing in a loop has a real problem (the diagnosis
  explains it). Giving up forgets the crashes: a start by the user later gets
  its restarts again. Until that start, the server says it was given up on.
- A restart that is due does nothing if the server was started, deleted or
  its setting turned off in the meantime.

Timers live in memory: closing MineControl cancels them.
"""

import logging
import threading
import time
from collections.abc import Callable
from datetime import timedelta
from typing import Protocol

from sqlalchemy.orm import Session

from minecontrol.db.database import Database
from minecontrol.db.models import EventLevel, StopReason
from minecontrol.db.types import utc_now
from minecontrol.services.errors import NotFoundError, ServiceError
from minecontrol.services.events import EventService
from minecontrol.services.lifecycle import Lifecycle, PendingRestart

logger = logging.getLogger(__name__)

MAX_RESTARTS = 3
WINDOW_SECONDS = 600.0
DELAYS = (10.0, 30.0, 60.0)  # before the 1st, 2nd and 3rd restart


class Timer(Protocol):
    def start(self) -> None: ...
    def cancel(self) -> None: ...


class _Timer:
    """A daemon ``threading.Timer``; tests use one they fire themselves."""

    def __init__(self, delay: float, action: Callable[[], None]) -> None:
        self._timer = threading.Timer(delay, action)
        self._timer.daemon = True

    def start(self) -> None:
        self._timer.start()

    def cancel(self) -> None:
        self._timer.cancel()


class CrashRestarter:
    def __init__(
        self,
        database: Database,
        lifecycle: Callable[[Session], Lifecycle],
        *,
        clock: Callable[[], float] = time.monotonic,
        timer: Callable[[float, Callable[[], None]], Timer] = _Timer,
        delays: tuple[float, ...] = DELAYS,
        window: float = WINDOW_SECONDS,
    ) -> None:
        if len(delays) != MAX_RESTARTS:
            raise ValueError(f"One delay per restart: {MAX_RESTARTS} expected.")
        self.database = database
        self.lifecycle = lifecycle
        self.clock = clock
        self.timer = timer
        self.delays = delays
        self.window = window
        self._lock = threading.Lock()
        self._crashes: dict[str, list[float]] = {}
        self._pending: dict[str, tuple[PendingRestart, Timer]] = {}
        self._abandoned: set[str] = set()
        self._closed = False

    def pending(self, server_id: str) -> PendingRestart | None:
        with self._lock:
            entry = self._pending.get(server_id)
            return entry[0] if entry else None

    def abandoned(self, server_id: str) -> bool:
        """Given up after too many crashes, and not started since."""
        with self._lock:
            return server_id in self._abandoned

    def forget(self, server_id: str) -> None:
        """The server is being started: a give-up is history."""
        with self._lock:
            self._abandoned.discard(server_id)

    # ------------------------------------------------------------------ exits

    def on_exit(self, server_id: str, reason: StopReason) -> None:
        """A ``ProcessManager`` exit listener."""
        if reason is not StopReason.CRASHED:
            return
        with self.database.session() as session:
            events = EventService(session)
            try:
                server = self.lifecycle(session).servers.get(server_id)
            except NotFoundError:
                return
            if not server.restart_on_crash:
                return
            now = self.clock()
            with self._lock:
                if self._closed:
                    return
                crashes = [at for at in self._crashes.get(server_id, []) if now - at < self.window]
                crashes.append(now)
                if len(crashes) > MAX_RESTARTS:
                    self._crashes.pop(server_id, None)
                    self._drop(server_id)
                    self._abandoned.add(server_id)
                    plan = None
                else:
                    self._crashes[server_id] = crashes
                    plan = self._plan(server_id, len(crashes))
            if plan is None:
                minutes = round(self.window / 60)
                events.record(
                    EventLevel.ERROR,
                    "server.crash_restart_abandoned",
                    f"« {server.name} » a planté {MAX_RESTARTS + 1} fois en {minutes} min : "
                    "plus de relance automatique. Le diagnostic en donne la cause probable.",
                    server,
                )
            else:
                delay = round(self.delays[plan.attempt - 1])
                events.record(
                    EventLevel.WARNING,
                    "server.crash_restart_scheduled",
                    f"« {server.name} » a planté : relance dans {delay} s "
                    f"({plan.attempt}/{plan.max_attempts})",
                    server,
                )
            session.commit()

    def _plan(self, server_id: str, attempt: int) -> PendingRestart:
        """Called with the lock held."""
        self._drop(server_id)
        self._abandoned.discard(server_id)
        delay = self.delays[attempt - 1]
        plan = PendingRestart(
            at=utc_now() + timedelta(seconds=delay), attempt=attempt, max_attempts=MAX_RESTARTS
        )
        timer = self.timer(delay, lambda: self._due(server_id, plan))
        self._pending[server_id] = (plan, timer)
        timer.start()
        return plan

    def _drop(self, server_id: str) -> None:
        """Called with the lock held."""
        entry = self._pending.pop(server_id, None)
        if entry is not None:
            entry[1].cancel()

    # ------------------------------------------------------------------ restart

    def _due(self, server_id: str, plan: PendingRestart) -> None:
        with self._lock:
            entry = self._pending.get(server_id)
            if self._closed or entry is None or entry[0] is not plan:
                return  # replaced or cancelled
            del self._pending[server_id]
        try:
            self._restart(server_id)
        except Exception:
            logger.exception("Restart after a crash of server %s failed", server_id)

    def _restart(self, server_id: str) -> None:
        with self.database.session() as session:
            lifecycle = self.lifecycle(session)
            try:
                server = lifecycle.servers.get(server_id)
            except NotFoundError:
                return  # deleted meanwhile
            if not server.restart_on_crash or lifecycle.status(server_id).active:
                return  # turned off, or started by the user meanwhile
            name = server.name
            try:
                lifecycle.start(server_id)
            except ServiceError as exc:
                logger.warning("Restart after a crash of %s refused: %s", server_id, exc.code)
                session.rollback()
                EventService(session).record(
                    EventLevel.ERROR,
                    "server.crash_restart_failed",
                    f"Relance de « {name} » impossible ({exc.code})",
                    lifecycle.servers.get(server_id),
                )
                session.commit()

    # ------------------------------------------------------------------ shutdown

    def shutdown(self) -> None:
        """MineControl is closing: no restart from now on."""
        with self._lock:
            self._closed = True
            for server_id in list(self._pending):
                self._drop(server_id)
