"""Players' statistics of a server, for a period (ADR 0033)."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request

from minecontrol.api.deps import get_layout, get_mojang_catalog, get_server_service
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.db.types import utc_now
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.stats import PlayerStatsResponse, ServerStatsResponse
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.errors import ServiceError
from minecontrol.services.servers import ServerService
from minecontrol.services.stat_history import Period, StatHistory
from minecontrol.services.stat_names import StatNames
from minecontrol.services.stats_report import StatsReport

router = APIRouter(tags=["stats"])

PlayerUuid = Annotated[
    str,
    Path(
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
        description="Player UUID",
    ),
]
PeriodQuery = Annotated[
    Period, Query(description="total, month (since the 1st) or week (since Monday)")
]


def get_stat_history(request: Request) -> StatHistory:
    history: StatHistory = request.app.state.stat_history
    return history


def get_stat_names(request: Request) -> StatNames:
    names: StatNames = request.app.state.stat_names
    return names


ServicesDep = Annotated[ServerService, Depends(get_server_service)]
LayoutDep = Annotated[DataLayout, Depends(get_layout)]
HistoryDep = Annotated[StatHistory, Depends(get_stat_history)]
NamesDep = Annotated[StatNames, Depends(get_stat_names)]


def _released(catalog: MojangCatalog, version_id: str) -> datetime | None:
    try:
        return catalog.version(version_id).version.released_at
    except ServiceError:
        return None  # unknown or offline: not called too old


@router.get(
    "/servers/{server_id}/stats",
    summary="Records, totals and ranking of the server's players for a period",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def server_stats(
    server_id: ServerId,
    service: ServicesDep,
    layout: LayoutDep,
    history: HistoryDep,
    names: NamesDep,
    catalog: Annotated[MojangCatalog, Depends(get_mojang_catalog)],
    period: PeriodQuery = Period.TOTAL,
) -> ServerStatsResponse:
    server = service.get(server_id)
    server_dir = layout.server_dir(server.id)
    report = StatsReport(history, now=utc_now())
    stats = report.server(
        server.id, server_dir, period, _released(catalog, server.minecraft_version)
    )
    ready = names.names(server_dir, server.minecraft_version) is not None
    return ServerStatsResponse.build(stats, ready)


@router.get(
    "/servers/{server_id}/stats/players/{uuid}",
    summary="Every statistic of one player for a period, with French names",
    responses={404: {"model": ErrorResponse, "description": "server_not_found, player_not_found"}},
)
def player_stats(
    server_id: ServerId,
    uuid: PlayerUuid,
    service: ServicesDep,
    layout: LayoutDep,
    history: HistoryDep,
    names: NamesDep,
    period: PeriodQuery = Period.TOTAL,
) -> PlayerStatsResponse:
    server = service.get(server_id)
    server_dir = layout.server_dir(server.id)
    translations = names.names(server_dir, server.minecraft_version)
    stats = StatsReport(history, now=utc_now()).player(
        server.id, server_dir, uuid, period, translations
    )
    return PlayerStatsResponse.from_stats(stats, translations is not None)
