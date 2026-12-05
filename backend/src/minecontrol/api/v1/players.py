"""Players of a server: online, whitelist, operators and bans (ADR 0017)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from minecontrol.api.deps import get_layout, get_lifecycle, get_server_service
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.metrics import PlayersResponse
from minecontrol.schemas.players import (
    BanResponse,
    ListedPlayerResponse,
    OperatorResponse,
    ServerPlayersResponse,
)
from minecontrol.services.lifecycle import Lifecycle, ServerStatus
from minecontrol.services.player_lists import read_player_lists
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
    view = lifecycle.status(server_id)
    process = view.process
    online = process.metrics.players if process and process.metrics else None
    lists = read_player_lists(layout.server_dir(server_id))
    return ServerPlayersResponse(
        server_id=server_id,
        running=view.status is ServerStatus.RUNNING,
        online=PlayersResponse.build(online) if online else None,
        whitelist_enabled=lists.whitelist_enabled,
        whitelist=[ListedPlayerResponse.build(player) for player in lists.whitelist],
        operators=[OperatorResponse.build(operator) for operator in lists.operators],
        banned_players=[BanResponse.build(ban) for ban in lists.banned_players],
        banned_ips=[BanResponse.build(ban) for ban in lists.banned_ips],
        unreadable=lists.unreadable,
    )
