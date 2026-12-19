"""Pre-generation of a server's world (ADR 0039)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from minecontrol.api.deps import (
    get_backups,
    get_layout,
    get_remote,
    get_server_installer,
    get_server_service,
)
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.db.models import WorldPregen
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.pregen import PregenRequest, PregenResponse
from minecontrol.services.backups import BackupManager
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.performance_mods import ADDON_CATALOGS
from minecontrol.services.plugin_catalog import PluginCatalog
from minecontrol.services.pregen import (
    RADII,
    PregenController,
    chunky_installed,
    chunky_released,
    estimated_bytes,
    install_chunky,
    pregen_available,
)
from minecontrol.services.remote import RemoteJson
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["servers"])


def get_pregen(request: Request) -> PregenController:
    controller: PregenController = request.app.state.pregen
    return controller


ServiceDep = Annotated[ServerService, Depends(get_server_service)]
PregenDep = Annotated[PregenController, Depends(get_pregen)]


def _response(
    service: ServerService, server_id: str, remote: RemoteJson | None = None
) -> PregenResponse:
    server = service.get(server_id)
    session = service.session
    session.commit()  # a fresh read: the controller writes from its own sessions
    row = session.get(WorldPregen, server_id)
    available = pregen_available(server.software)
    installed = chunky_installed(session, server_id)
    released = None
    if remote is not None and available and not installed:
        catalog = PluginCatalog(remote, ADDON_CATALOGS[server.software])
        released = chunky_released(catalog, server.minecraft_version)
    return PregenResponse(
        available=available,
        installed=installed,
        released=released,
        radius_blocks=row.radius_blocks if row else None,
        chunks=row.chunks if row else 0,
        percent=row.percent if row else 0.0,
        state=row.state if row else None,
        estimated_bytes=estimated_bytes(row.radius_blocks) if row else None,
        radii=list(RADII),
    )


@router.get(
    "/servers/{server_id}/pregen",
    summary="Pre-generation of the server's world: target area and progress",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def get_server_pregen(
    server_id: ServerId,
    service: ServiceDep,
    remote: Annotated[RemoteJson, Depends(get_remote)],
) -> PregenResponse:
    return _response(service, server_id, remote)


@router.put(
    "/servers/{server_id}/pregen",
    summary="Choose the area to pre-generate; installs Chunky on a stopped server if needed",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {"model": ErrorResponse, "description": "server_running, install_running"},
        422: {
            "model": ErrorResponse,
            "description": "invalid_radius, pregen_not_supported, chunky_not_released",
        },
        503: {"model": ErrorResponse, "description": "chunky_unavailable, source_unreachable"},
    },
)
def set_server_pregen(
    server_id: ServerId,
    body: PregenRequest,
    backups: Annotated[BackupManager, Depends(get_backups)],
    service: ServiceDep,
    controller: PregenDep,
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
    remote: Annotated[RemoteJson, Depends(get_remote)],
    layout: Annotated[DataLayout, Depends(get_layout)],
) -> PregenResponse:
    server = service.get(server_id)
    if not pregen_available(server.software):
        raise RuleViolationError(
            "pregen_not_supported", "Pre-generation needs Paper, Fabric, NeoForge or Forge."
        )
    if body.radius_blocks not in RADII:
        raise RuleViolationError(
            "invalid_radius", f"The radius must be one of {', '.join(map(str, RADII))}."
        )
    if not chunky_installed(service.session, server_id):
        if service.open_run(server_id) is not None:
            raise ConflictError("server_running", "Stop the server to install Chunky.")
        if installer.is_installing(server_id):
            raise ConflictError("install_running", "This server is being installed.")
        catalog = PluginCatalog(remote, ADDON_CATALOGS[server.software])
        install_chunky(
            service.session, server, catalog, installer.client, layout.server_dir(server_id)
        )
        service.session.commit()
    with backups.exclusive(server_id):
        controller.set_radius(server_id, body.radius_blocks)
    return _response(service, server_id)


@router.post(
    "/servers/{server_id}/pregen/pause",
    summary="Pause the pre-generation until the user resumes it",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, pregen_not_enabled"}
    },
)
def pause_server_pregen(
    server_id: ServerId, service: ServiceDep, controller: PregenDep
) -> PregenResponse:
    service.get(server_id)
    controller.pause(server_id)
    return _response(service, server_id)


@router.post(
    "/servers/{server_id}/pregen/resume",
    summary="Let the pre-generation run again while the server is empty",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, pregen_not_enabled"}
    },
)
def resume_server_pregen(
    server_id: ServerId, service: ServiceDep, controller: PregenDep
) -> PregenResponse:
    service.get(server_id)
    controller.resume(server_id)
    return _response(service, server_id)
