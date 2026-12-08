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

Remote access (ADR 0031): while the user has enabled it, Tailscale Serve
forwards the user's own devices to 127.0.0.1 with ``Host: <this PC>.ts.net``.
That one name, and its ``https://`` origin, are accepted too; such requests are
marked ``remote`` and must then carry a session (``api/remote_auth.py``).
"""

import logging
from collections.abc import Callable, Iterable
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


def host_name(host: str | None) -> str | None:
    """The name of a well-formed ``Host`` header (lower case, port removed), else None."""
    if not host or any(char.isspace() for char in host):
        return None
    try:
        parts = urlsplit(f"//{host}")
        _ = parts.port  # raises ValueError on a malformed port
    except ValueError:
        return None
    if parts.username is not None or parts.path or parts.query or parts.fragment:
        return None
    return parts.hostname


def is_allowed_host(host: str | None) -> bool:
    """True for a loopback ``Host`` header (any port)."""
    return host_name(host) in LOOPBACK_HOSTNAMES


def is_remote(scope: Scope) -> bool:
    """True for a request that came through remote access (marked by the middleware)."""
    state = scope.get("state")
    return bool(state and state.get("remote"))


def _no_remote_host() -> str | None:
    return None


class LocalOnlyMiddleware:
    """ASGI middleware checking ``Host`` and ``Origin`` on HTTP and WebSocket requests."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        allowed_origins: Iterable[str],
        remote_host: Callable[[], str | None] = _no_remote_host,
    ) -> None:
        self.app = app
        self.allowed_origins = frozenset(origin.lower() for origin in allowed_origins)
        # This PC's Tailscale name while remote access is enabled, else None
        self.remote_host = remote_host

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        hosts = headers.getlist("host")
        name = host_name(hosts[0]) if len(hosts) == 1 else None
        remote_host = self.remote_host()
        remote = remote_host is not None and name == remote_host.lower()
        if name not in LOOPBACK_HOSTNAMES and not remote:
            logger.warning("Rejected request with Host header %r", hosts)
            await self._reject(scope, receive, send, 400, "invalid_host", "Invalid Host header.")
            return

        allowed = self.allowed_origins
        if remote:
            scope.setdefault("state", {})["remote"] = True
            allowed = frozenset({f"https://{remote_host}".lower()})
        origins = headers.getlist("origin")
        if origins and (len(origins) != 1 or origins[0].lower() not in allowed):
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
