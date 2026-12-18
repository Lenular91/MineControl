"""Remote access: password, sessions and throttled attempts (ADR 0031).

Only requests that come through the private network (Tailscale Serve) need a
session; this PC itself never does. Nothing secret is stored in clear: the
password as scrypt, each session token as SHA-256.
"""

import base64
import hashlib
import hmac
import math
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from minecontrol.db.models import EventLevel, RemoteAccess, RemoteSession
from minecontrol.db.types import utc_now
from minecontrol.services.errors import RuleViolationError, ServiceError
from minecontrol.services.events import EventService

MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 200
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 1
SALT_BYTES = 16
FREE_ATTEMPTS = 5
FIRST_WAIT_SECONDS = 60
MAX_WAIT_SECONDS = 3600
REMEMBERED_SESSION = timedelta(days=30)
BROWSER_SESSION = timedelta(hours=8)


class RemoteLockedError(ServiceError):
    """Too many wrong passwords: wait ``retry_after`` seconds."""

    def __init__(self, retry_after: int) -> None:
        minutes = math.ceil(retry_after / 60)
        super().__init__(
            "remote_locked",
            f"Trop d'essais incorrects. Réessayez dans {minutes} min.",
        )
        self.retry_after = retry_after


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    encode = base64.b64encode
    return (
        f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${encode(salt).decode()}${encode(digest).decode()}"
    )


def _verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=base64.b64decode(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class RemoteAuth:
    def __init__(self, session: Session, now: Callable[[], datetime] = utc_now) -> None:
        self.session = session
        self.now = now

    def settings(self) -> RemoteAccess:
        settings = self.session.get(RemoteAccess, 1)
        if settings is None:
            settings = RemoteAccess(id=1, enabled=False, failed_attempts=0)
            self.session.add(settings)
            self.session.flush()
        return settings

    def set_password(self, password: str) -> None:
        if len(password) < MIN_PASSWORD_LENGTH:
            raise RuleViolationError(
                "remote_password_too_short",
                f"Le mot de passe doit faire au moins {MIN_PASSWORD_LENGTH} caractères.",
            )
        if len(password) > MAX_PASSWORD_LENGTH:
            raise RuleViolationError(
                "remote_password_too_long",
                f"Le mot de passe doit faire au plus {MAX_PASSWORD_LENGTH} caractères.",
            )
        settings = self.settings()
        settings.password_hash = _hash_password(password)
        settings.failed_attempts = 0
        settings.locked_until = None
        self.close_all()

    def check_password(self, password: str) -> bool:
        """True if right; counts failures and makes the next attempts wait."""
        settings = self.settings()
        now = self.now()
        if settings.locked_until is not None and now < settings.locked_until:
            remaining = (settings.locked_until - now).total_seconds()
            raise RemoteLockedError(math.ceil(remaining))
        if settings.password_hash is not None and _verify_password(
            password[:MAX_PASSWORD_LENGTH], settings.password_hash
        ):
            settings.failed_attempts = 0
            settings.locked_until = None
            return True
        settings.failed_attempts += 1
        if settings.failed_attempts >= FREE_ATTEMPTS:
            doublings = min(settings.failed_attempts - FREE_ATTEMPTS, 10)
            wait = min(FIRST_WAIT_SECONDS * 2**doublings, MAX_WAIT_SECONDS)
            settings.locked_until = now + timedelta(seconds=wait)
        EventService(self.session).record(
            EventLevel.WARNING,
            "remote.login_failed",
            "Mot de passe incorrect pour l'accès à distance.",
        )
        return False

    def open_session(self, remember: bool) -> tuple[str, datetime | None]:
        """A new session token (to set as cookie) and the cookie's expiry (None: browser)."""
        now = self.now()
        token = secrets.token_urlsafe(32)
        lifetime = REMEMBERED_SESSION if remember else BROWSER_SESSION
        self.session.add(
            RemoteSession(token_hash=_token_hash(token), created_at=now, expires_at=now + lifetime)
        )
        self.session.flush()
        return token, (now + lifetime if remember else None)

    def session_valid(self, token: str | None) -> bool:
        now = self.now()
        self.session.execute(delete(RemoteSession).where(RemoteSession.expires_at <= now))
        if not token:
            return False
        found = self.session.scalar(
            select(RemoteSession).where(RemoteSession.token_hash == _token_hash(token))
        )
        return found is not None

    def remaining_seconds(self, token: str) -> float:
        expires = self.session.scalar(
            select(RemoteSession.expires_at).where(RemoteSession.token_hash == _token_hash(token))
        )
        return max(0.0, (expires - self.now()).total_seconds()) if expires else 0.0

    def close_session(self, token: str) -> None:
        self.session.execute(
            delete(RemoteSession).where(RemoteSession.token_hash == _token_hash(token))
        )

    def close_all(self) -> None:
        self.session.execute(delete(RemoteSession))

    def enable(self, host: str) -> None:
        settings = self.settings()
        if settings.password_hash is None:
            raise RuleViolationError(
                "remote_password_required",
                "Choisissez d'abord un mot de passe pour l'accès à distance.",
            )
        settings.enabled = True
        settings.host = host

    def disable(self) -> None:
        settings = self.settings()
        settings.enabled = False
        self.close_all()
