"""Remote requests need a signed-in session (ADR 0031).

Requests from this PC never do. A request marked ``remote`` by
``LocalOnlyMiddleware`` (it came through Tailscale Serve) reaches the API or a
WebSocket only with a valid ``minecontrol_session`` cookie. The interface's
own files and the sign-in routes stay open, so the login page can load.
"""

from http.cookies import SimpleCookie

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from minecontrol.api.errors import error_response
from minecontrol.api.security import is_remote
from minecontrol.db.database import Database
from minecontrol.services.remote_auth import RemoteAuth

SESSION_COOKIE = "minecontrol_session"
_POLICY_VIOLATION = 1008
_OPEN_ROUTES = frozenset({("GET", "/api/v1/remote/session"), ("POST", "/api/v1/remote/login")})


def session_token(headers: Headers) -> str | None:
    cookie = SimpleCookie()
    for raw in headers.getlist("cookie"):
        try:
            cookie.load(raw)
        except Exception:  # noqa: S112 - a malformed cookie is simply absent
            continue
    morsel = cookie.get(SESSION_COOKIE)
    return morsel.value if morsel else None


def _session_valid(database: Database, token: str | None) -> bool:
    with database.session() as session:
        valid = RemoteAuth(session).session_valid(token)
        session.commit()  # expired sessions are swept
        return valid


class RemoteSessionMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket") or not is_remote(scope):
            await self.app(scope, receive, send)
            return
        path: str = scope["path"]
        method = scope.get("method", "GET")
        guarded = path.startswith(("/api/", "/ws/")) or path in ("/api", "/ws")
        if not guarded or (method, path) in _OPEN_ROUTES:
            await self.app(scope, receive, send)
            return
        database: Database = scope["app"].state.database
        token = session_token(Headers(scope=scope))
        if await run_in_threadpool(_session_valid, database, token):
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": _POLICY_VIOLATION})
            return
        await error_response(
            401, "remote_login_required", "Connectez-vous pour utiliser MineControl à distance."
        )(scope, receive, send)
