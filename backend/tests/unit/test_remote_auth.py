"""Remote access password, sessions and throttling (services/remote_auth.py)."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from minecontrol.db.models import Event, EventLevel
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.remote_auth import RemoteAuth, RemoteLockedError

PASSWORD = "correct horse battery"  # noqa: S105 - test value


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


def _auth(session: Session, clock: Clock | None = None) -> RemoteAuth:
    auth = RemoteAuth(session, now=clock or Clock())
    return auth


def test_password_is_hashed_and_checked(session: Session) -> None:
    auth = _auth(session)
    auth.set_password(PASSWORD)
    stored = auth.settings().password_hash
    assert stored is not None
    assert stored.startswith("scrypt$")
    assert PASSWORD not in stored
    assert auth.check_password(PASSWORD) is True
    assert auth.check_password("wrong password!") is False


def test_no_password_never_matches(session: Session) -> None:
    assert _auth(session).check_password("") is False


def test_short_password_is_refused(session: Session) -> None:
    with pytest.raises(RuleViolationError) as raised:
        _auth(session).set_password("123456789")
    assert raised.value.code == "remote_password_too_short"


def test_password_change_ends_sessions(session: Session) -> None:
    auth = _auth(session)
    auth.set_password(PASSWORD)
    token, _ = auth.open_session(remember=True)
    assert auth.session_valid(token) is True
    auth.set_password("another long password")
    assert auth.session_valid(token) is False


def test_lockout_blocks_even_the_right_password(session: Session) -> None:
    clock = Clock()
    auth = _auth(session, clock)
    auth.set_password(PASSWORD)
    for _ in range(5):
        assert auth.check_password("nope nope nope") is False
    with pytest.raises(RemoteLockedError) as raised:
        auth.check_password(PASSWORD)
    assert raised.value.retry_after == 60
    clock.advance(61)
    assert auth.check_password("still wrong!!") is False
    with pytest.raises(RemoteLockedError) as raised:
        auth.check_password(PASSWORD)
    assert raised.value.retry_after == 120


def test_lockout_is_capped_and_reset(session: Session) -> None:
    clock = Clock()
    auth = _auth(session, clock)
    auth.set_password(PASSWORD)
    for _ in range(30):
        try:
            auth.check_password("nope nope nope")
        except RemoteLockedError as exc:
            assert exc.retry_after <= 3600
            clock.advance(exc.retry_after + 1)
    assert auth.settings().locked_until is not None
    assert auth.settings().locked_until - clock.now <= timedelta(seconds=3600)  # type: ignore[operator]
    clock.advance(3601)
    assert auth.check_password(PASSWORD) is True
    assert auth.settings().failed_attempts == 0


def test_failed_attempt_is_logged(session: Session) -> None:
    auth = _auth(session)
    auth.set_password(PASSWORD)
    auth.check_password("nope nope nope")
    session.flush()
    events = session.scalars(select(Event).where(Event.kind == "remote.login_failed")).all()
    assert len(events) == 1
    assert events[0].level == EventLevel.WARNING


def test_session_expiry(session: Session) -> None:
    clock = Clock()
    auth = _auth(session, clock)
    auth.set_password(PASSWORD)
    short, short_cookie = auth.open_session(remember=False)
    long, long_cookie = auth.open_session(remember=True)
    assert short_cookie is None
    assert long_cookie == clock.now + timedelta(days=30)
    clock.advance(8 * 3600 + 1)
    assert auth.session_valid(short) is False
    assert auth.session_valid(long) is True
    clock.advance(30 * 86400)
    assert auth.session_valid(long) is False
    assert auth.session_valid(None) is False
    assert auth.session_valid("forged") is False


def test_close_session(session: Session) -> None:
    auth = _auth(session)
    auth.set_password(PASSWORD)
    token, _ = auth.open_session(remember=False)
    auth.close_session(token)
    assert auth.session_valid(token) is False


def test_enable_requires_a_password(session: Session) -> None:
    with pytest.raises(RuleViolationError) as raised:
        _auth(session).enable("pc.tail1234.ts.net")
    assert raised.value.code == "remote_password_required"


def test_enable_and_disable(session: Session) -> None:
    auth = _auth(session)
    auth.set_password(PASSWORD)
    auth.enable("pc.tail1234.ts.net")
    assert auth.settings().enabled is True
    assert auth.settings().host == "pc.tail1234.ts.net"
    token, _ = auth.open_session(remember=True)
    auth.disable()
    assert auth.settings().enabled is False
    assert auth.session_valid(token) is False
