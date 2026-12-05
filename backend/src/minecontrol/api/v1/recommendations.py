"""Settings worth changing for a server; applied only by the user (ADR 0021)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from minecontrol.api.deps import (
    SessionDep,
    get_console,
    get_layout,
    get_server_service,
    get_tps_readings,
)
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.recommendations import RecommendationResponse, RecommendationsResponse
from minecontrol.services.console import ConsoleHub
from minecontrol.services.diagnostics import Diagnostics
from minecontrol.services.recommendations import facts_for, lagging, recommend
from minecontrol.services.servers import ServerService
from minecontrol.services.tps import TpsReadings

router = APIRouter(tags=["servers"])


@router.get(
    "/servers/{server_id}/recommendations",
    summary="Settings worth changing, with why; nothing is changed",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def server_recommendations(
    server_id: ServerId,
    session: SessionDep,
    service: Annotated[ServerService, Depends(get_server_service)],
    layout: Annotated[DataLayout, Depends(get_layout)],
    console: Annotated[ConsoleHub, Depends(get_console)],
    readings: Annotated[TpsReadings, Depends(get_tps_readings)],
) -> RecommendationsResponse:
    server = service.get(server_id)
    diagnosis = Diagnostics(session, layout, console).diagnose(server_id)
    facts = facts_for(
        server,
        system_memory_mb=service.system_memory_mb,
        server_dir=layout.server_dir(server_id),
        findings=diagnosis.findings,
        tps=readings.last(server_id),
    )
    return RecommendationsResponse(
        server_id=server_id,
        lagging=lagging(facts),
        items=[RecommendationResponse.build(item) for item in recommend(facts)],
    )
