from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status

from minecontrol.api.deps import (
    get_event_service,
    get_java_selector,
    get_mojang_catalog,
    get_paper_catalog,
    get_server_installer,
    get_server_management,
    get_server_service,
)
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.servers import (
    EulaRequest,
    EventListResponse,
    EventResponse,
    ServerCreateRequest,
    ServerInstallResponse,
    ServerListResponse,
    ServerResponse,
    ServerUpdateRequest,
)
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.errors import ConflictError
from minecontrol.services.events import DEFAULT_RECENT_LIMIT, MAX_RECENT_LIMIT, EventService
from minecontrol.services.java_selection import JavaSelector
from minecontrol.services.paper import PaperCatalog
from minecontrol.services.server_creation import ServerCreation
from minecontrol.services.server_installs import ServerInstaller, ServerInstallJob
from minecontrol.services.server_management import ServerManagement
from minecontrol.services.servers import NewServer, ServerChanges, ServerService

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


def _install(job: ServerInstallJob) -> ServerInstallResponse:
    return ServerInstallResponse(
        server_id=job.server_id,
        phase=job.phase,
        downloaded_bytes=job.downloaded_bytes,
        total_bytes=job.total_bytes,
        error_code=job.error_code,
        error_message=job.error_message,
        started_at=job.started_at,
    )


@router.post(
    "/servers",
    status_code=status.HTTP_201_CREATED,
    tags=["servers"],
    summary="Create a server and install its files (background)",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "version_not_found, server_jar_not_available, "
            "paper_version_not_found, paper_build_not_available",
        },
        409: {"model": ErrorResponse, "description": "name_taken, port_taken"},
        422: {
            "model": ErrorResponse,
            "description": "invalid_*, memory_exceeds_system, java_not_available",
        },
        503: {"model": ErrorResponse, "description": "source_unreachable"},
    },
)
def create_server(
    request: ServerCreateRequest,
    service: Annotated[ServerService, Depends(get_server_service)],
    mojang: Annotated[MojangCatalog, Depends(get_mojang_catalog)],
    paper: Annotated[PaperCatalog, Depends(get_paper_catalog)],
    java: Annotated[JavaSelector, Depends(get_java_selector)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
) -> ServerResponse:
    server = ServerCreation(service, mojang, paper, java).create(
        NewServer(
            name=request.name,
            software=request.software,
            minecraft_version=request.minecraft_version,
            java_major=0,  # chosen from the catalogue
            memory_min_mb=request.memory_min_mb,
            memory_max_mb=request.memory_max_mb,
            port=request.port,
            max_players=request.max_players,
            gamemode=request.gamemode,
            difficulty=request.difficulty,
            motd=request.motd,
            accept_eula=request.accept_eula,
        )
    )
    installer.start(server.id)
    service.session.refresh(server)
    return ServerResponse.build(server, running=False)


@router.get(
    "/servers/{server_id}/install",
    tags=["servers"],
    summary="Installation progress of a server",
    responses={404: {"model": ErrorResponse, "description": "install_not_found"}},
)
def get_server_install(
    server_id: ServerId, installer: Annotated[ServerInstaller, Depends(get_server_installer)]
) -> ServerInstallResponse:
    return _install(installer.get(server_id))


@router.post(
    "/servers/{server_id}/install",
    status_code=status.HTTP_202_ACCEPTED,
    tags=["servers"],
    summary="Install the server's files again (after a failure, or to repair them)",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {"model": ErrorResponse, "description": "server_running, install_running"},
    },
)
def reinstall_server(
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
) -> ServerInstallResponse:
    server = service.get(server_id)
    if service.open_run(server.id) is not None:
        raise ConflictError("server_running", "Stop the server first.")
    return _install(installer.start(server.id))


@router.patch(
    "/servers/{server_id}",
    tags=["servers"],
    summary="Change a stopped server's settings",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "server_running, install_running, name_taken, port_taken",
        },
        422: {"model": ErrorResponse, "description": "invalid_*, memory_exceeds_system"},
    },
)
def update_server(
    server_id: ServerId,
    request: ServerUpdateRequest,
    management: Annotated[ServerManagement, Depends(get_server_management)],
) -> ServerResponse:
    server = management.update(server_id, ServerChanges(**request.model_dump(exclude_unset=True)))
    return ServerResponse.build(server, running=False)


@router.post(
    "/servers/{server_id}/eula",
    tags=["servers"],
    summary="Record the user's explicit acceptance of the Minecraft EULA",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def accept_server_eula(
    server_id: ServerId,
    request: EulaRequest,
    management: Annotated[ServerManagement, Depends(get_server_management)],
) -> ServerResponse:
    server = management.accept_eula(server_id)
    return ServerResponse.build(server, running=management.servers.open_run(server.id) is not None)


@router.delete(
    "/servers/{server_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["servers"],
    summary="Delete a stopped server and its folder (world included)",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "server_running, install_running, server_files_in_use",
        },
        422: {"model": ErrorResponse, "description": "confirmation_mismatch"},
    },
)
def delete_server(
    server_id: ServerId,
    confirm: Annotated[str, Query(description="Repeat the server name to confirm", max_length=64)],
    management: Annotated[ServerManagement, Depends(get_server_management)],
) -> Response:
    management.delete(server_id, confirm_name=confirm)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
