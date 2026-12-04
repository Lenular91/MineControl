from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from minecontrol.api.deps import get_event_service, get_server_service
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.servers import (
    EventListResponse,
    EventResponse,
    ServerListResponse,
    ServerResponse,
)
from minecontrol.services.events import DEFAULT_RECENT_LIMIT, MAX_RECENT_LIMIT, EventService
from minecontrol.services.servers import ServerService

router = APIRouter()

ServerId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="Server id")]


@router.get("/servers", tags=["servers"], summary="Configured servers")
def list_servers(
    service: Annotated[ServerService, Depends(get_server_service)],
) -> ServerListResponse:
    servers = service.list()
    running = service.running_ids()
    return ServerListResponse(
        items=[ServerResponse.build(server, running=server.id in running) for server in servers],
        total=len(servers),
        running=sum(server.id in running for server in servers),
    )


@router.get(
    "/servers/{server_id}",
    tags=["servers"],
    summary="One server",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def get_server(
    server_id: ServerId, service: Annotated[ServerService, Depends(get_server_service)]
) -> ServerResponse:
    server = service.get(server_id)
    return ServerResponse.build(server, running=service.open_run(server.id) is not None)


@router.get("/events", tags=["events"], summary="Recent events, newest first")
def list_events(
    service: Annotated[EventService, Depends(get_event_service)],
    limit: Annotated[int, Query(ge=1, le=MAX_RECENT_LIMIT)] = DEFAULT_RECENT_LIMIT,
    server_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{32}$")] = None,
) -> EventListResponse:
    events = service.recent(limit=limit, server_id=server_id)
    return EventListResponse(
        items=[
            EventResponse(
                id=event.id,
                created_at=event.created_at,
                level=event.level,
                kind=event.kind,
                message=event.message,
                server_id=event.server_id,
            )
            for event in events
        ]
    )
