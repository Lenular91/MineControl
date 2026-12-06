"""Starting the servers the user chose when MineControl starts (ADR 0023).

- Only servers whose ``start_with_app`` is on, in name order, one after the
  other: each is waited for until ready (or stopped, or ``READY_TIMEOUT``)
  before the next, so big servers do not all ask for memory at once.
- Never a server whose EULA was not accepted: MineControl never accepts it.
  A server that cannot start (not installed, no EULA, no Java, not enough
  memory, port taken…) is skipped and the event says why.
- A server still running from before (an orphan) is left as it is.
- In a thread: MineControl's own start is not delayed. Closing MineControl
  stops the sequence.
"""

import logging
import threading
import time
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from minecontrol.db.database import Database
from minecontrol.db.models import EventLevel, Server
from minecontrol.services.errors import ServiceError
from minecontrol.services.events import EventService
from minecontrol.services.lifecycle import Lifecycle, ServerStatus

logger = logging.getLogger(__name__)

READY_TIMEOUT = 180.0  # seconds to wait for one server before the next
POLL_SECONDS = 0.5


class AutoStart:
    def __init__(
        self,
        database: Database,
        lifecycle: Callable[[Session], Lifecycle],
        *,
        ready_timeout: float = READY_TIMEOUT,
        poll_seconds: float = POLL_SECONDS,
    ) -> None:
        self.database = database
        self.lifecycle = lifecycle
        self.ready_timeout = ready_timeout
        self.poll_seconds = poll_seconds
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="autostart", daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=10)

    def _run(self) -> None:
        try:
            self.run()
        except Exception:
            logger.exception("Starting servers with MineControl failed")

    def run(self) -> list[str]:
        """Start the chosen servers, one by one; returns those started."""
        with self.database.session() as session:
            chosen = list(
                session.scalars(
                    select(Server.id).where(Server.start_with_app).order_by(Server.name)
                )
            )
        started: list[str] = []
        for server_id in chosen:
            if self._stop.is_set():
                break
            if self._start(server_id):
                started.append(server_id)
                self._wait(server_id)
        return started

    def _start(self, server_id: str) -> bool:
        with self.database.session() as session:
            lifecycle = self.lifecycle(session)
            server = session.get(Server, server_id)
            if server is None or not server.start_with_app:
                return False  # deleted or turned off meanwhile
            if lifecycle.status(server_id).active:
                return False  # an orphan, or already started by the user
            name = server.name
            reason: str | None = None
            try:  # refused without an accepted EULA, like any start
                lifecycle.start(server_id)
            except ServiceError as exc:
                reason = exc.code
            # The start was written by another session: read again before writing,
            # or SQLite refuses a write based on an older read.
            session.rollback()
            server = lifecycle.servers.get(server_id)
            if reason is not None:
                EventService(session).record(
                    EventLevel.WARNING,
                    "server.autostart_failed",
                    f"« {name} » n'a pas démarré avec MineControl ({reason})",
                    server,
                )
            else:
                EventService(session).record(
                    EventLevel.INFO,
                    "server.autostarted",
                    f"« {name} » démarré avec MineControl",
                    server,
                )
            session.commit()
            return reason is None

    def _wait(self, server_id: str) -> None:
        deadline = time.monotonic() + self.ready_timeout
        while not self._stop.wait(self.poll_seconds):
            with self.database.session() as session:
                status = self.lifecycle(session).status(server_id).status
            if status in (ServerStatus.RUNNING, ServerStatus.STOPPED):
                return
            if time.monotonic() >= deadline:
                logger.info("Server %s not ready in time: starting the next one", server_id)
                return
