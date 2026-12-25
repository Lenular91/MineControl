from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Response, status

from minecontrol.api.deps import (
    get_backups,
    get_event_service,
    get_fabric_catalog,
    get_forge_catalog,
    get_java_selector,
    get_layout,
    get_lifecycle,
    get_mojang_catalog,
    get_neoforge_catalog,
    get_paper_catalog,
    get_server_installer,
    get_server_management,
    get_server_service,
)
from minecontrol.core.paths import DataLayout
from minecontrol.db.models import Difficulty, FkGame, GameMode, ServerSoftware
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.servers import (
    DifficultyRequest,
    EulaRequest,
    EventListResponse,
    EventResponse,
    ReliabilityRequest,
    ServerCreateRequest,
    ServerInstallResponse,
    ServerListResponse,
    ServerResponse,
    ServerUpdateRequest,
    time_to_minute,
)
from minecontrol.services import fk_hanami
from minecontrol.services.backups import BackupManager
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.events import DEFAULT_RECENT_LIMIT, MAX_RECENT_LIMIT, EventService
from minecontrol.services.fabric import FabricCatalog
from minecontrol.services.fk_commands import DEFAULT_TEAMS, supports_oldschool
from minecontrol.services.fk_layout import base_spots, border_side
from minecontrol.services.fk_setup import check_fk_server
from minecontrol.services.forge import ForgeCatalog
from minecontrol.services.java_selection import JavaSelector
from minecontrol.services.lifecycle import STOPPED, Lifecycle, ServerStatus
from minecontrol.services.minigames import check_minigames_server
from minecontrol.services.neoforge import NeoForgeCatalog
from minecontrol.services.paper import PaperCatalog
from minecontrol.services.performance_mods import fabric_covers
from minecontrol.services.pregen import pregen_available
from minecontrol.services.server_creation import ServerCreation
from minecontrol.services.server_installs import ServerInstaller, ServerInstallJob
from minecontrol.services.server_management import ServerManagement
from minecontrol.services.servers import NewServer, Reliability, ServerChanges, ServerService

router = APIRouter()

ServerId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="Server id")]
LayoutDep = Annotated[DataLayout, Depends(get_layout)]


@router.get("/servers", tags=["servers"], summary="Configured servers")
def list_servers(
    layout: LayoutDep,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerListResponse:
    servers = service.list()
    items = [
        ServerResponse.build(server, lifecycle.status(server.id), layout) for server in servers
    ]
    return ServerListResponse(
        items=items, total=len(items), running=sum(item.running for item in items)
    )


@router.get(
    "/servers/{server_id}",
    tags=["servers"],
    summary="One server",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def get_server(
    layout: LayoutDep,
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerResponse:
    server = service.get(server_id)
    return ServerResponse.build(server, lifecycle.status(server.id), layout)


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
            "paper_version_not_found, paper_build_not_available, "
            "neoforge_version_not_found, neoforge_build_not_available, "
            "forge_version_not_found, forge_build_not_available",
        },
        409: {"model": ErrorResponse, "description": "name_taken, port_taken"},
        422: {
            "model": ErrorResponse,
            "description": "invalid_*, memory_exceeds_system, java_not_available, "
            "fk_needs_paper, fk_legacy_version",
        },
        503: {"model": ErrorResponse, "description": "source_unreachable"},
    },
)
def create_server(
    layout: LayoutDep,
    request: ServerCreateRequest,
    service: Annotated[ServerService, Depends(get_server_service)],
    mojang: Annotated[MojangCatalog, Depends(get_mojang_catalog)],
    paper: Annotated[PaperCatalog, Depends(get_paper_catalog)],
    fabric: Annotated[FabricCatalog, Depends(get_fabric_catalog)],
    neoforge: Annotated[NeoForgeCatalog, Depends(get_neoforge_catalog)],
    forge: Annotated[ForgeCatalog, Depends(get_forge_catalog)],
    java: Annotated[JavaSelector, Depends(get_java_selector)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
) -> ServerResponse:
    software, vanilla_optimized, performance = _optimization(request, fabric)
    fallen_kingdom = request.fallen_kingdom
    max_players = request.max_players
    if fallen_kingdom is not None:
        check_fk_server(software, request.minecraft_version, fallen_kingdom.combat)
        if fallen_kingdom.map_id == "oldschool" and not supports_oldschool(
            request.minecraft_version
        ):
            raise RuleViolationError(
                "fk_map_version", "Oldschool requires Minecraft 26.3 or later."
            )
        if fallen_kingdom.map_id == fk_hanami.KEY:
            fk_hanami.check_version(request.minecraft_version)
        max_players = fallen_kingdom.expected_players + int(bool(fallen_kingdom.host))
    if request.minigames:
        if fallen_kingdom is not None:
            raise RuleViolationError(
                "minigames_exclusive", "A server is either for Fallen Kingdom or for minigames."
            )
        check_minigames_server(software, request.minecraft_version)
    server = ServerCreation(service, mojang, paper, fabric, java, neoforge, forge).create(
        NewServer(
            name=request.name,
            software=software,
            minecraft_version=request.minecraft_version,
            java_major=0,  # chosen from the catalogue
            memory_min_mb=request.memory_min_mb,
            memory_max_mb=request.memory_max_mb,
            port=request.port,
            max_players=max_players,
            gamemode=GameMode.ADVENTURE if request.minigames else request.gamemode,
            difficulty=Difficulty.PEACEFUL if request.minigames else request.difficulty,
            motd=request.motd,
            jvm_profile=request.jvm_profile,
            accept_eula=request.accept_eula,
            vanilla_optimized=vanilla_optimized,
            minigames=request.minigames,
        )
    )
    if fallen_kingdom is not None:
        groups = fallen_kingdom.groups
        spots = base_spots(border_side(fallen_kingdom.expected_players), len(groups))
        service.session.add(
            FkGame(
                game_master=fallen_kingdom.host,
                teams=[
                    {"name": name, "color": color, "x": x, "z": z, "players": players}
                    for (name, color), (x, z), players in zip(
                        DEFAULT_TEAMS, spots, groups, strict=False
                    )
                ],
                arenas={"": {"request": fallen_kingdom.map_id}} if fallen_kingdom.map_id else {},
                server_id=server.id,
                combat=fallen_kingdom.combat,
                expected_players=fallen_kingdom.expected_players,
                border_side=border_side(fallen_kingdom.expected_players),
            )
        )
        service.session.commit()
    installer.start(
        server.id,
        fabric_api=(
            request.fabric_api
            and server.software is ServerSoftware.FABRIC
            and not vanilla_optimized
        ),
        performance=performance,
        pregen=request.pregen
        and not request.minigames
        and not (fallen_kingdom and fallen_kingdom.map_id)
        and pregen_available(server.software),
    )
    service.session.refresh(server)
    return ServerResponse.build(server, STOPPED, layout)


def _optimization(
    request: ServerCreateRequest, fabric: FabricCatalog
) -> tuple[ServerSoftware, bool, bool]:
    """The software to create, whether it is a Vanilla optimisé, whether the
    installation adds the performance mods (ADR 0038)."""
    software = request.software
    if not request.optimized or software is ServerSoftware.PAPER:
        return software, False, False
    if software is not ServerSoftware.VANILLA:
        return software, False, True
    if fabric_covers(fabric, request.minecraft_version.strip()):
        return ServerSoftware.FABRIC, True, True
    return software, False, False  # plain Vanilla: nothing to optimize it with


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
    "/servers/{server_id}/install/skip-world",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["servers"],
    summary="Skip the world's preparation at the end of an installation",
    responses={404: {"model": ErrorResponse, "description": "install_not_found"}},
)
def skip_world(
    server_id: ServerId, installer: Annotated[ServerInstaller, Depends(get_server_installer)]
) -> Response:
    installer.skip_world(server_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
    backups: Annotated[BackupManager, Depends(get_backups)],
    service: Annotated[ServerService, Depends(get_server_service)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
) -> ServerInstallResponse:
    server = service.get(server_id)
    if service.open_run(server.id) is not None:
        raise ConflictError("server_running", "Stop the server first.")
    with backups.exclusive(server.id):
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
    layout: LayoutDep,
    server_id: ServerId,
    request: ServerUpdateRequest,
    management: Annotated[ServerManagement, Depends(get_server_management)],
) -> ServerResponse:
    server = management.update(server_id, ServerChanges(**request.model_dump(exclude_unset=True)))
    return ServerResponse.build(server, STOPPED, layout)  # only stopped servers can change


@router.put(
    "/servers/{server_id}/difficulty",
    tags=["servers"],
    summary="Change the difficulty, in game at once when the server runs",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "server_not_running (starting), server_stopping, console_unavailable",
        },
        422: {"model": ErrorResponse, "description": "validation_error"},
    },
)
def set_server_difficulty(
    layout: LayoutDep,
    server_id: ServerId,
    request: DifficultyRequest,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerResponse:
    service.get(server_id)
    if lifecycle.status(server_id).status is not ServerStatus.STOPPED:
        # Refused while starting or stopping; server.properties is rewritten at start.
        lifecycle.send_internal(server_id, f"minecraft:difficulty {request.difficulty.value}")
    server = service.set_difficulty(server_id, request.difficulty)
    return ServerResponse.build(server, lifecycle.status(server.id), layout)


@router.put(
    "/servers/{server_id}/reliability",
    tags=["servers"],
    summary="Restart after a crash, restart daily, start with MineControl (running or not)",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        422: {"model": ErrorResponse, "description": "validation_error"},
    },
)
def set_server_reliability(
    layout: LayoutDep,
    server_id: ServerId,
    request: ReliabilityRequest,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerResponse:
    server = service.set_reliability(
        server_id,
        Reliability(
            restart_on_crash=request.restart_on_crash,
            daily_restart_minute=time_to_minute(request.daily_restart_time),
            start_with_app=request.start_with_app,
        ),
    )
    return ServerResponse.build(server, lifecycle.status(server.id), layout)


@router.post(
    "/servers/{server_id}/eula",
    tags=["servers"],
    summary="Record the user's explicit acceptance of the Minecraft EULA",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def accept_server_eula(
    layout: LayoutDep,
    server_id: ServerId,
    request: EulaRequest,
    management: Annotated[ServerManagement, Depends(get_server_management)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerResponse:
    server = management.accept_eula(server_id)
    return ServerResponse.build(server, lifecycle.status(server.id), layout)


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


_LIFECYCLE_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "server_not_found"},
}


@router.post(
    "/servers/{server_id}/start",
    tags=["servers"],
    summary="Start a server (it is ready once its status is running)",
    responses={
        **_LIFECYCLE_ERRORS,
        409: {
            "model": ErrorResponse,
            "description": "server_running, server_orphaned, port_unavailable, start_failed, "
            "shutting_down",
        },
        422: {
            "model": ErrorResponse,
            "description": "server_not_installed, eula_not_accepted, java_not_installed, "
            "not_enough_memory",
        },
        503: {"model": ErrorResponse, "description": "source_unreachable"},
    },
)
def start_server(
    layout: LayoutDep,
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerResponse:
    view = lifecycle.start(server_id)
    return ServerResponse.build(service.get(server_id), view, layout)


@router.post(
    "/servers/{server_id}/stop",
    tags=["servers"],
    summary="Stop a server gracefully (stop command, or MSMP for an orphan)",
    responses={
        **_LIFECYCLE_ERRORS,
        409: {"model": ErrorResponse, "description": "server_not_running"},
        422: {"model": ErrorResponse, "description": "graceful_stop_unavailable"},
        503: {"model": ErrorResponse, "description": "msmp_unreachable"},
    },
)
def stop_server(
    layout: LayoutDep,
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerResponse:
    view = lifecycle.stop(server_id)
    return ServerResponse.build(service.get(server_id), view, layout)


@router.post(
    "/servers/{server_id}/restart",
    tags=["servers"],
    summary="Stop gracefully, then start again (or start a stopped server)",
    responses={
        **_LIFECYCLE_ERRORS,
        409: {"model": ErrorResponse, "description": "server_orphaned, and start errors"},
        422: {"model": ErrorResponse, "description": "start errors"},
    },
)
def restart_server(
    layout: LayoutDep,
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerResponse:
    view = lifecycle.restart(server_id)
    return ServerResponse.build(service.get(server_id), view, layout)


@router.post(
    "/servers/{server_id}/force-stop",
    tags=["servers"],
    summary="Kill the server's process (last resort: unsaved progress may be lost)",
    responses={
        **_LIFECYCLE_ERRORS,
        409: {"model": ErrorResponse, "description": "server_not_running, graceful_stop_pending"},
        422: {"model": ErrorResponse, "description": "confirmation_mismatch"},
    },
)
def force_stop_server(
    layout: LayoutDep,
    server_id: ServerId,
    confirm: Annotated[str, Query(description="Repeat the server name to confirm", max_length=64)],
    service: Annotated[ServerService, Depends(get_server_service)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerResponse:
    view = lifecycle.force_stop(server_id, confirm_name=confirm)
    return ServerResponse.build(service.get(server_id), view, layout)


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
