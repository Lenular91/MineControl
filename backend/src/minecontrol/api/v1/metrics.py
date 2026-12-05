"""Resource use of a server: its last measure and the last hour (ADR 0016)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from minecontrol.api.deps import (
    get_lifecycle,
    get_metrics,
    get_server_service,
    get_tps_readings,
)
from minecontrol.api.v1.servers import ServerId
from minecontrol.db.types import utc_now
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.metrics import (
    MetricSampleResponse,
    PlayersResponse,
    ServerMetricsResponse,
    TpsResponse,
)
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.metrics import MetricsSampler
from minecontrol.services.servers import ServerService
from minecontrol.services.tps import TpsProbe, TpsReadings

router = APIRouter(tags=["metrics"])


@router.get(
    "/servers/{server_id}/metrics",
    summary="CPU, memory and players of a server, with the last hour",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def server_metrics(
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    metrics: Annotated[MetricsSampler, Depends(get_metrics)],
    readings: Annotated[TpsReadings, Depends(get_tps_readings)],
) -> ServerMetricsResponse:
    server = service.get(server_id)
    view = lifecycle.status(server_id)
    process = view.process
    live = process is not None and metrics.latest(server_id, pid=process.pid) is not None
    players = process.metrics.players if process and process.metrics else None
    tps = readings.since(server_id, process.started_at) if process else None
    return ServerMetricsResponse(
        server_id=server_id,
        status=view.status,
        live=live,
        interval_seconds=metrics.interval,
        uptime_seconds=(
            max(0.0, (utc_now() - process.started_at).total_seconds()) if process else None
        ),
        memory_max_bytes=server.memory_max_mb * 2**20,
        max_players=server.max_players,
        players=PlayersResponse.build(players) if players else None,
        tps=TpsResponse.build(tps) if tps else None,
        samples=[MetricSampleResponse.build(sample) for sample in metrics.history(server_id)],
    )


@router.post(
    "/servers/{server_id}/metrics/tps",
    summary="Measure a running server's ticks per second, with a console command",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "server_not_running, server_stopping, console_unavailable (orphan)",
        },
        422: {"model": ErrorResponse, "description": "tps_unsupported (Vanilla before 1.20.3)"},
        503: {"model": ErrorResponse, "description": "tps_no_answer, source_unreachable"},
    },
)
def measure_tps(
    server_id: ServerId,
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    readings: Annotated[TpsReadings, Depends(get_tps_readings)],
) -> TpsResponse:
    reading = TpsProbe(lifecycle, readings).measure(server_id)
    return TpsResponse.build(reading)
