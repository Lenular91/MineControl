import time
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from minecontrol import __version__
from minecontrol.api.deps import get_database, get_started_at
from minecontrol.db.database import Database
from minecontrol.schemas.health import DatabaseHealth, HealthResponse
from minecontrol.services.backup_restore import recovery_count

router = APIRouter(tags=["health"])


@router.get("/health", summary="Backend liveness")
def get_health(
    request: Request,
    started_at: Annotated[float, Depends(get_started_at)],
    database: Annotated[Database, Depends(get_database)],
) -> HealthResponse:
    """Always 200 while the backend runs; ``status`` tells whether all components work."""
    db_status = database.status()
    return HealthResponse(
        status="ok" if db_status.ok else "degraded",
        version=__version__,
        source_profile=request.app.state.settings.source_profile,
        recovery_folders=recovery_count(request.app.state.layout.servers_dir),
        uptime_seconds=round(time.monotonic() - started_at, 3),
        database=DatabaseHealth(
            status="ok" if db_status.ok else "error", revision=db_status.revision
        ),
    )
