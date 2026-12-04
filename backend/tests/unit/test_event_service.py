from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from minecontrol.db.models import Event, EventLevel
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.events import MAX_MESSAGE_LENGTH, EventService


@pytest.fixture
def events(session: Session) -> EventService:
    return EventService(session)


def test_record_is_saved_by_the_callers_commit(events: EventService, session: Session) -> None:
    events.record(EventLevel.INFO, "app.started", "MineControl a démarré")
    session.rollback()
    assert events.recent() == []

    events.record(EventLevel.INFO, "app.started", "MineControl a démarré")
    session.commit()
    assert [event.kind for event in events.recent()] == ["app.started"]


@pytest.mark.parametrize(
    "kind", ["started", "App.started", "app.", "app..started", "a." + "b" * 70]
)
def test_record_refuses_malformed_kinds(events: EventService, kind: str) -> None:
    with pytest.raises(ValueError, match="kind"):
        events.record(EventLevel.INFO, kind, "message")


def test_long_messages_are_truncated(events: EventService) -> None:
    event = events.record(EventLevel.ERROR, "server.crashed", "x" * 1000)

    assert len(event.message) == MAX_MESSAGE_LENGTH
    assert event.message.endswith("…")


def test_recent_is_newest_first_and_limited(events: EventService, session: Session) -> None:
    start = datetime(2026, 12, 4, 18, 0, tzinfo=UTC)
    for minute in range(5):
        session.add(
            Event(
                created_at=start + timedelta(minutes=minute % 3),  # ties broken by id
                level=EventLevel.INFO,
                kind="test.event",
                message=str(minute),
            )
        )
    session.commit()

    assert [event.message for event in events.recent(limit=4)] == ["2", "4", "1", "3"]


@pytest.mark.parametrize("limit", [0, 201])
def test_recent_limit_bounds(events: EventService, limit: int) -> None:
    with pytest.raises(RuleViolationError) as error:
        events.recent(limit=limit)
    assert error.value.code == "invalid_limit"
