"""Playing with friends: the server's port on the box, and the firewall (ADR 0032)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Request, status
from starlette.concurrency import run_in_threadpool

from minecontrol.api.deps import get_layout, get_lifecycle, get_server_service
from minecontrol.api.v1.remote import LocalOnly
from minecontrol.core.paths import DataLayout
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.friends import FriendsRequest, FriendsResponse
from minecontrol.services import firewall
from minecontrol.services.friends import FriendsAccess
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.player_lists import whitelist_empty
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["friends"])

ServerId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="Server id")]
NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "server_not_found"}
}


def get_friends(request: Request) -> FriendsAccess:
    friends: FriendsAccess = request.app.state.friends
    return friends


def get_allow_port() -> firewall.AllowPort:
    return firewall.allow_port


FriendsDep = Annotated[FriendsAccess, Depends(get_friends)]
ServicesDep = Annotated[ServerService, Depends(get_server_service)]
LayoutDep = Annotated[DataLayout, Depends(get_layout)]


def _response(
    server_id: str, friends: FriendsAccess, layout: DataLayout, *, opened: bool, allow_public: bool
) -> FriendsResponse:
    enabled = friends.whitelist(server_id)
    return FriendsResponse.build(
        open_to_friends=opened,
        status=friends.status(server_id),
        whitelist_enabled=enabled,
        whitelist_empty=whitelist_empty(layout, server_id) if enabled else None,
        allow_public=allow_public,
    )


@router.get(
    "/servers/{server_id}/friends", summary="Open to friends: option and state", responses=NOT_FOUND
)
def get_server_friends(
    server_id: ServerId, service: ServicesDep, friends: FriendsDep, layout: LayoutDep
) -> FriendsResponse:
    server = service.get(server_id)
    return _response(
        server.id, friends, layout, opened=server.open_to_friends, allow_public=server.allow_public
    )


@router.put(
    "/servers/{server_id}/friends",
    summary="Turn the option on or off (opens or closes at once if the server runs)",
    responses=NOT_FOUND,
)
def set_server_friends(
    server_id: ServerId,
    request: FriendsRequest,
    service: ServicesDep,
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    friends: FriendsDep,
    layout: LayoutDep,
) -> FriendsResponse:
    server = service.get(server_id)
    running = lifecycle.status(server.id).active
    friends.set_open(server.id, request.open, running=running, allow_public=request.allow_public)
    return _response(
        server.id,
        friends,
        layout,
        opened=request.open,
        allow_public=request.open and request.allow_public,
    )


@router.post(
    "/servers/{server_id}/friends/firewall",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Allow the server's port in the Windows firewall (asks Windows; this PC only)",
    dependencies=[LocalOnly],
    responses={
        **NOT_FOUND,
        403: {"model": ErrorResponse, "description": "remote_local_only"},
        409: {"model": ErrorResponse, "description": "firewall_cancelled"},
        503: {"model": ErrorResponse, "description": "firewall_failed"},
    },
)
async def allow_server_in_firewall(
    server_id: ServerId,
    service: ServicesDep,
    allow_port: Annotated[firewall.AllowPort, Depends(get_allow_port)],
) -> None:
    server = service.get(server_id)
    # Waits for the user's answer to Windows: off the event loop.
    await run_in_threadpool(allow_port, server.name, server.port)
