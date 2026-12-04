import time
from typing import Annotated

from fastapi import APIRouter, Depends

from minecontrol import __version__
from minecontrol.api.deps import get_started_at
from minecontrol.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", summary="Backend liveness")
def get_health(started_at: Annotated[float, Depends(get_started_at)]) -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=__version__,
        uptime_seconds=round(time.monotonic() - started_at, 3),
    )
