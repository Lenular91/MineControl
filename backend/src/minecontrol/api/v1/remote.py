"""Remote access through the user's private network (ADR 0031).

Signing in works from anywhere; the settings (password, enable, disable) only
from this PC: a stolen session can never turn remote access into something
else, nor lock the owner out.
"""

import logging
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from starlette.concurrency import run_in_threadpool

from minecontrol.api.deps import SessionDep
from minecontrol.api.errors import ApiError
from minecontrol.api.remote_auth import SESSION_COOKIE, session_token
from minecontrol.api.security import is_remote
from minecontrol.db.models import RemoteAccess
from minecontrol.schemas.remote import (
    LoginRequest,
    PasswordRequest,
    RemoteEnableResponse,
    RemoteSessionResponse,
    RemoteStatusResponse,
    TailscaleStatusModel,
)
from minecontrol.services.remote_auth import RemoteAuth, RemoteLockedError
from minecontrol.services.tailscale import (
    Tailscale,
    TailscaleError,
    TailscaleState,
    TailscaleStatus,
    find_tailscale,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/remote", tags=["remote"])


def get_tailscale(request: Request) -> Tailscale:
    return Tailscale(request.app.state.settings.port, executable=find_tailscale())


TailscaleDep = Annotated[Tailscale, Depends(get_tailscale)]


def _local_only(request: Request) -> None:
    if is_remote(request.scope):
        raise ApiError(
            403,
            "remote_local_only",
            "Ce réglage ne se change que depuis le PC où MineControl est installé.",
        )


LocalOnly = Depends(_local_only)


def _status(settings: RemoteAccess, tailscale: TailscaleStatus) -> RemoteStatusResponse:
    url = f"https://{settings.host}/" if settings.enabled and settings.host else None
    return RemoteStatusResponse(
        password_set=settings.password_hash is not None,
        enabled=settings.enabled,
        url=url,
        tailscale=TailscaleStatusModel(**asdict(tailscale)),
    )


@router.get("/session", summary="Is this request remote, and signed in?")
def get_session_state(request: Request, session: SessionDep) -> RemoteSessionResponse:
    if not is_remote(request.scope):
        return RemoteSessionResponse(remote=False, authenticated=True)
    token = session_token(request.headers)
    valid = RemoteAuth(session).session_valid(token)
    session.commit()
    return RemoteSessionResponse(remote=True, authenticated=valid)


@router.post("/login", status_code=204, summary="Sign in with the remote access password")
def login(body: LoginRequest, session: SessionDep, response: Response) -> None:
    auth = RemoteAuth(session)
    try:
        valid = auth.check_password(body.password)
    except RemoteLockedError as exc:
        raise ApiError(429, exc.code, exc.message) from None
    if not valid:
        session.commit()  # the failed attempt counts
        raise ApiError(401, "remote_bad_password", "Mot de passe incorrect.")
    token, expires = auth.open_session(body.remember)
    session.commit()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        expires=expires,
        path="/",
        secure=True,
        httponly=True,
        samesite="strict",
    )


@router.post("/logout", status_code=204, summary="Sign this device out")
def logout(request: Request, session: SessionDep, response: Response) -> None:
    token = session_token(request.headers)
    if token:
        RemoteAuth(session).close_session(token)
        session.commit()
        request.app.state.remote_sockets.revoke(token)
    response.delete_cookie(SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="strict")


@router.get("", summary="Remote access settings and Tailscale state")
async def get_remote(session: SessionDep, tailscale: TailscaleDep) -> RemoteStatusResponse:
    state = await run_in_threadpool(tailscale.status)
    settings = RemoteAuth(session).settings()
    session.commit()
    return _status(settings, state)


@router.put("/password", status_code=204, dependencies=[LocalOnly], summary="Set the password")
def set_password(request: Request, body: PasswordRequest, session: SessionDep) -> None:
    RemoteAuth(session).set_password(body.password)  # signs every device out
    session.commit()
    request.app.state.remote_sockets.revoke()


@router.post("/enable", dependencies=[LocalOnly], summary="Open remote access via Tailscale")
async def enable(
    request: Request, session: SessionDep, tailscale: TailscaleDep
) -> RemoteEnableResponse:
    auth = RemoteAuth(session)
    if auth.settings().password_hash is None:
        raise ApiError(
            422,
            "remote_password_required",
            "Choisissez d'abord un mot de passe pour l'accès à distance.",
        )
    state = await run_in_threadpool(tailscale.status)
    if state.state != TailscaleState.RUNNING or state.dns_name is None:
        raise ApiError(
            409, "tailscale_not_ready", "Tailscale doit être installé, lancé et connecté."
        )
    try:
        await run_in_threadpool(tailscale.serve)
    except TailscaleError as exc:
        if exc.consent_url is None:
            raise ApiError(502, exc.code, exc.message) from None
        return RemoteEnableResponse(
            status=_status(auth.settings(), state), consent_url=exc.consent_url
        )
    auth.enable(state.dns_name)
    session.commit()
    request.app.state.remote_host = state.dns_name
    serving = await run_in_threadpool(tailscale.status)
    return RemoteEnableResponse(status=_status(auth.settings(), serving), consent_url=None)


@router.post("/disable", dependencies=[LocalOnly], summary="Close remote access")
async def disable(
    request: Request, session: SessionDep, tailscale: TailscaleDep
) -> RemoteStatusResponse:
    # MineControl refuses the Tailscale name from now on, whatever Tailscale does.
    request.app.state.remote_host = None
    auth = RemoteAuth(session)
    auth.disable()  # signs every device out
    session.commit()
    request.app.state.remote_sockets.revoke()
    try:
        await run_in_threadpool(tailscale.stop_serving)
    except TailscaleError as exc:
        # Already refused above; the page shows Tailscale's real state.
        logger.warning("Tailscale Serve could not be turned off: %s", exc.message)
    state = await run_in_threadpool(tailscale.status)
    return _status(auth.settings(), state)
