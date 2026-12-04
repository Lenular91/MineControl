"""Keep the administration API usable only from this machine's own pages.

Binding to 127.0.0.1 stops network access, but a malicious website open in the
user's browser can still reach 127.0.0.1:

- **DNS rebinding**: ``evil.example`` re-resolves to 127.0.0.1 and becomes
  "same-origin". Its requests carry ``Host: evil.example`` → rejected (400).
- **Cross-site requests**: forms, ``fetch`` and above all WebSockets, which
  CORS does not protect. Browsers send an ``Origin`` header with them; any
  origin other than MineControl itself (or the Vite dev server) → rejected (403).

Requests without ``Origin`` (curl, scripts, same-origin GET) are accepted: they
do not come from a foreign web page.
"""

import logging
from collections.abc import Iterable
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from minecontrol.api.errors import error_response

logger = logging.getLogger(__name__)

LOOPBACK_HOSTNAMES = frozenset({"127.0.0.1", "localhost", "::1"})
_ORIGIN_HOSTS = ("127.0.0.1", "localhost", "[::1]")
_POLICY_VIOLATION = 1008


def allowed_origins(ports: Iterable[int]) -> frozenset[str]:
    """Exact ``http://host:port`` origins of MineControl pages on this machine."""
    origins: set[str] = set()
    for port in ports:
        for host in _ORIGIN_HOSTS:
            origins.add(f"http://{host}:{port}")
            if port == 80:
                origins.add(f"http://{host}")  # browsers omit the default port
    return frozenset(origins)


def is_allowed_host(host: str | None) -> bool:
    """True for a loopback ``Host`` header (any port)."""
    if not host or any(char.isspace() for char in host):
        return False
    try:
        parts = urlsplit(f"//{host}")
        _ = parts.port  # raises ValueError on a malformed port
    except ValueError:
        return False
    if parts.username is not None or parts.path or parts.query or parts.fragment:
        return False
    return parts.hostname in LOOPBACK_HOSTNAMES


class LocalOnlyMiddleware:
    """ASGI middleware checking ``Host`` and ``Origin`` on HTTP and WebSocket requests."""

    def __init__(self, app: ASGIApp, *, allowed_origins: Iterable[str]) -> None:
        self.app = app
        self.allowed_origins = frozenset(origin.lower() for origin in allowed_origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        hosts = headers.getlist("host")
        if len(hosts) != 1 or not is_allowed_host(hosts[0]):
            logger.warning("Rejected request with Host header %r", hosts)
            await self._reject(scope, receive, send, 400, "invalid_host", "Invalid Host header.")
            return

        origins = headers.getlist("origin")
        if origins and (len(origins) != 1 or origins[0].lower() not in self.allowed_origins):
            logger.warning("Rejected request from Origin %r", origins)
            await self._reject(
                scope, receive, send, 403, "origin_not_allowed", "Origin not allowed."
            )
            return

        await self.app(scope, receive, send)

    @staticmethod
    async def _reject(
        scope: Scope, receive: Receive, send: Send, status_code: int, code: str, message: str
    ) -> None:
        if scope["type"] == "websocket":
            # Closing before accept makes the server answer the handshake with 403.
            await send({"type": "websocket.close", "code": _POLICY_VIOLATION})
            return
        await error_response(status_code, code, message)(scope, receive, send)
