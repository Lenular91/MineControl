"""Players of a server: online, whitelist, operators and bans, and changes to them (ADR 0017)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from minecontrol.api.deps import get_layout, get_lifecycle, get_server_service
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.metrics import PlayersResponse
from minecontrol.schemas.players import (
    PlayerActionRequest,
    PlayerActionResult,
    ServerPlayersResponse,
)
from minecontrol.services.lifecycle import Lifecycle, ServerStatus
from minecontrol.services.player_actions import PlayerActions
from minecontrol.services.player_lists import PlayerLists, read_player_lists
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["players"])


@router.get(
    "/servers/{server_id}/players",
    summary="Online players, whitelist, operators and bans of a server",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def server_players(
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    layout: Annotated[DataLayout, Depends(get_layout)],
) -> ServerPlayersResponse:
    service.get(server_id)
    return _players(server_id, lifecycle, read_player_lists(layout.server_dir(server_id)))


@router.post(
    "/servers/{server_id}/players/actions",
    summary="Change a running server's whitelist, operators or bans, or kick a player",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "server_not_running, server_stopping, console_unavailable (orphan)",
        },
        422: {
            "model": ErrorResponse,
            "description": "invalid_player_name, invalid_ip_address, invalid_reason, "
            "invalid_player_action",
        },
    },
)
def player_action(
    server_id: ServerId,
    request: PlayerActionRequest,
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    layout: Annotated[DataLayout, Depends(get_layout)],
) -> PlayerActionResult:
    outcome = PlayerActions(lifecycle, layout).apply(
        server_id, request.action, request.target, request.reason
    )
    return PlayerActionResult(
        command=outcome.command,
        applied=outcome.applied,
        players=_players(server_id, lifecycle, outcome.lists),
    )


def _players(server_id: str, lifecycle: Lifecycle, lists: PlayerLists) -> ServerPlayersResponse:
    view = lifecycle.status(server_id)
    process = view.process
    online = process.metrics.players if process and process.metrics else None
    return ServerPlayersResponse.build(
        server_id,
        view.status is ServerStatus.RUNNING,
        PlayersResponse.build(online) if online else None,
        lists,
    )
