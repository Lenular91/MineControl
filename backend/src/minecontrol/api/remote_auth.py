"""Remote requests need a signed-in session (ADR 0031).

Requests from this PC never do. A request marked ``remote`` by
``LocalOnlyMiddleware`` (it came through Tailscale Serve) reaches the API or a
WebSocket only with a valid ``minecontrol_session`` cookie. The interface's
own files and the sign-in routes stay open, so the login page can load.
"""

import asyncio
import threading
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


def _remaining(database: Database, token: str) -> float:
    with database.session() as session:
        return RemoteAuth(session).remaining_seconds(token)


class RemoteSockets:
    """One registry per app. Revocations can originate on HTTP worker threads."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._connections: dict[asyncio.Future[None], str] = {}

    def revoke(self, token: str | None = None) -> None:
        with self._lock:
            for future, current in self._connections.items():
                if token is None or token == current:
                    future.get_loop().call_soon_threadsafe(self._end, future)

    @staticmethod
    def _end(future: asyncio.Future[None]) -> None:
        if not future.done():
            future.set_result(None)

    async def serve(
        self, token: str, app: ASGIApp, scope: Scope, receive: Receive, send: Send
    ) -> None:
        state = scope["app"].state
        revoked: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        with self._lock:
            self._connections[revoked] = token  # before the DB read, so no logout is missed
        try:
            lifetime = await run_in_threadpool(_remaining, state.database, token)
            if lifetime > 0 and not revoked.done() and state.remote_host is not None:
                task = asyncio.ensure_future(app(scope, receive, send))
                try:
                    done, _ = await asyncio.wait(
                        {task, revoked}, timeout=lifetime, return_when=asyncio.FIRST_COMPLETED
                    )
                    if task in done:
                        await task
                        return
                finally:
                    if not task.done():
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)
            await send({"type": "websocket.close", "code": _POLICY_VIOLATION})
        finally:
            with self._lock:
                self._connections.pop(revoked, None)
            revoked.cancel()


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
        if scope["type"] == "websocket":
            sockets: RemoteSockets = scope["app"].state.remote_sockets
            await sockets.serve(token or "", self.app, scope, receive, send)
            return
        if await run_in_threadpool(_session_valid, database, token):
            await self.app(scope, receive, send)
            return
        await error_response(
            401, "remote_login_required", "Connectez-vous pour utiliser MineControl à distance."
        )(scope, receive, send)
