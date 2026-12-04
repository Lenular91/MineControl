"""The event journal shown as "recent events"."""

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from minecontrol.db.models import Event, EventLevel, Server
from minecontrol.services.errors import RuleViolationError

MAX_MESSAGE_LENGTH = 500
DEFAULT_RECENT_LIMIT = 20
MAX_RECENT_LIMIT = 200
_KIND = re.compile(r"[a-z][a-z_]*(\.[a-z][a-z_]*)+")  # e.g. "server.created"


class EventService:
    """Adds and reads journal entries. Adding never commits: the caller does,
    so an event is saved together with the change it describes."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def record(
        self, level: EventLevel, kind: str, message: str, server: Server | None = None
    ) -> Event:
        if not _KIND.fullmatch(kind) or len(kind) > 64:
            raise ValueError(f"Invalid event kind: {kind!r}")
        if len(message) > MAX_MESSAGE_LENGTH:
            message = message[: MAX_MESSAGE_LENGTH - 1] + "…"
        event = Event(level=level, kind=kind, message=message, server=server)
        self.session.add(event)
        return event

    def recent(
        self, limit: int = DEFAULT_RECENT_LIMIT, server_id: str | None = None
    ) -> list[Event]:
        """Newest first."""
        if not 1 <= limit <= MAX_RECENT_LIMIT:
            raise RuleViolationError(
                "invalid_limit", f"limit must be between 1 and {MAX_RECENT_LIMIT}."
            )
        query = select(Event).order_by(Event.created_at.desc(), Event.id.desc()).limit(limit)
        if server_id is not None:
            query = query.where(Event.server_id == server_id)
        return list(self.session.scalars(query))
