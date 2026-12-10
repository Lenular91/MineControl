"""Console of a server: commands and their history (the output is on a WebSocket)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from minecontrol.api.deps import SessionDep, get_lifecycle, get_server_service
from minecontrol.api.v1.servers import LayoutDep, ServerId
from minecontrol.schemas.console import (
    ConsoleCommandRequest,
    ConsoleCommandResponse,
    ConsoleCommandResult,
    ConsoleHistoryResponse,
)
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.servers import ServerResponse
from minecontrol.services.console_commands import ConsoleHistory
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["console"])


@router.post(
    "/servers/{server_id}/console/commands",
    summary="Send a command to a running server's console",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "server_not_running, server_stopping, console_unavailable (orphan)",
        },
        422: {"model": ErrorResponse, "description": "invalid_command"},
    },
)
def send_command(
    layout: LayoutDep,
    server_id: ServerId,
    request: ConsoleCommandRequest,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ConsoleCommandResult:
    outcome = lifecycle.send_command(server_id, request.command)
    return ConsoleCommandResult(
        command=ConsoleCommandResponse.build(outcome.command),
        stopping=outcome.stopping,
        server=ServerResponse.build(service.get(server_id), outcome.view, layout),
    )


@router.get(
    "/servers/{server_id}/console/commands",
    summary="Commands sent to this server's console, oldest first",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def command_history(
    server_id: ServerId,
    session: SessionDep,
    service: Annotated[ServerService, Depends(get_server_service)],
) -> ConsoleHistoryResponse:
    service.get(server_id)
    entries = ConsoleHistory(session).recent(server_id)
    return ConsoleHistoryResponse(items=[ConsoleCommandResponse.build(entry) for entry in entries])
