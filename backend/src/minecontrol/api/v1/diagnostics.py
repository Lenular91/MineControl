"""Probable causes of a server's problems, read in its own output (ADR 0021)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from minecontrol.api.deps import SessionDep, get_console, get_layout, get_server_service
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.schemas.diagnostics import DiagnosticsResponse
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.services.console import ConsoleHub
from minecontrol.services.diagnostics import Diagnostics
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["servers"])


@router.get(
    "/servers/{server_id}/diagnostics",
    summary="Probable causes of a crash or of a slow server, from the last run's output",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def server_diagnostics(
    server_id: ServerId,
    session: SessionDep,
    service: Annotated[ServerService, Depends(get_server_service)],
    layout: Annotated[DataLayout, Depends(get_layout)],
    console: Annotated[ConsoleHub, Depends(get_console)],
) -> DiagnosticsResponse:
    service.get(server_id)
    diagnosis = Diagnostics(session, layout, console).diagnose(server_id)
    return DiagnosticsResponse.build(server_id, diagnosis)
