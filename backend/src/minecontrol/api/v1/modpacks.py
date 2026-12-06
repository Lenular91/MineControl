"""Servers made from a Modrinth modpack (ADR 0025)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response, status
from starlette.concurrency import run_in_threadpool

from minecontrol.api.deps import (
    get_fabric_catalog,
    get_java_selector,
    get_layout,
    get_mojang_catalog,
    get_paper_catalog,
    get_server_installer,
    get_server_service,
)
from minecontrol.core.paths import DataLayout
from minecontrol.db.models import ServerSoftware
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.modpacks import ModpackPreviewResponse, ModpackServerCreateRequest
from minecontrol.schemas.servers import ServerResponse
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.fabric import FabricCatalog
from minecontrol.services.java_selection import JavaSelector
from minecontrol.services.lifecycle import STOPPED
from minecontrol.services.modpack_installs import ModpackServers, ModpackUploads
from minecontrol.services.modpacks import MAX_ARCHIVE_BYTES
from minecontrol.services.paper import PaperCatalog
from minecontrol.services.server_creation import ServerCreation
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.servers import NewServer, ServerService

router = APIRouter(tags=["modpacks"])

UploadId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="Received pack")]
_PACK_RULES = (
    "modpack_invalid, modpack_unsafe_path, modpack_untrusted_host, modpack_too_large, "
    "modpack_loader_unsupported"
)


def get_uploads(layout: Annotated[DataLayout, Depends(get_layout)]) -> ModpackUploads:
    return ModpackUploads(layout)


UploadsDep = Annotated[ModpackUploads, Depends(get_uploads)]


@router.post(
    "/modpacks/uploads",
    status_code=status.HTTP_201_CREATED,
    summary="Send a .mrpack (the raw request body); answers with what it holds",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "fabric_version_not_found, fabric_loader_not_found",
        },
        422: {"model": ErrorResponse, "description": f"{_PACK_RULES}, insufficient_disk_space"},
        503: {"model": ErrorResponse, "description": "source_unreachable"},
    },
)
async def upload_modpack(
    request: Request,
    uploads: UploadsDep,
    fabric: Annotated[FabricCatalog, Depends(get_fabric_catalog)],
) -> ModpackPreviewResponse:
    length = request.headers.get("content-length", "")
    upload = await run_in_threadpool(uploads.begin, int(length) if length.isdigit() else None)
    try:
        received = 0
        with upload.temporary.open("wb") as file:
            async for chunk in request.stream():
                received += len(chunk)
                if received > MAX_ARCHIVE_BYTES:
                    raise RuleViolationError(
                        "modpack_too_large", "The modpack is larger than 1 GiB."
                    )
                await run_in_threadpool(file.write, chunk)
    except BaseException:
        upload.temporary.unlink(missing_ok=True)
        raise
    pack = await run_in_threadpool(uploads.finish, upload)
    try:
        # Fabric must publish this game version and this exact loader.
        await run_in_threadpool(fabric.server, pack.minecraft, pack.loader_version)
    except BaseException:
        uploads.discard(upload.upload_id)
        raise
    return ModpackPreviewResponse.build(upload.upload_id, pack)


@router.delete(
    "/modpacks/uploads/{upload_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Forget a received .mrpack (the wizard was left)",
)
def discard_modpack(upload_id: UploadId, uploads: UploadsDep) -> Response:
    uploads.discard(upload_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/servers/modpack",
    status_code=status.HTTP_201_CREATED,
    tags=["servers"],
    summary="Create a Fabric server from a received .mrpack and install it (background)",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "modpack_upload_not_found, version_not_found, "
            "fabric_version_not_found, fabric_loader_not_found",
        },
        409: {"model": ErrorResponse, "description": "name_taken, port_taken"},
        422: {
            "model": ErrorResponse,
            "description": f"invalid_*, memory_exceeds_system, java_not_available, {_PACK_RULES}",
        },
        503: {"model": ErrorResponse, "description": "source_unreachable"},
    },
)
def create_modpack_server(
    request: ModpackServerCreateRequest,
    uploads: UploadsDep,
    layout: Annotated[DataLayout, Depends(get_layout)],
    service: Annotated[ServerService, Depends(get_server_service)],
    mojang: Annotated[MojangCatalog, Depends(get_mojang_catalog)],
    paper: Annotated[PaperCatalog, Depends(get_paper_catalog)],
    fabric: Annotated[FabricCatalog, Depends(get_fabric_catalog)],
    java: Annotated[JavaSelector, Depends(get_java_selector)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
) -> ServerResponse:
    creation = ServerCreation(service, mojang, paper, fabric, java)
    server = ModpackServers(service.session, layout, creation, uploads).create(
        request.upload_id,
        NewServer(
            name=request.name,
            software=ServerSoftware.FABRIC,
            minecraft_version="",  # the pack's
            java_major=0,  # chosen from the catalogue
            memory_min_mb=request.memory_min_mb,
            memory_max_mb=request.memory_max_mb,
            port=request.port,
            max_players=request.max_players,
            gamemode=request.gamemode,
            difficulty=request.difficulty,
            motd=request.motd,
            jvm_profile=request.jvm_profile,
            accept_eula=request.accept_eula,
        ),
        file_name=request.file_name,
    )
    installer.start(server.id)
    service.session.refresh(server)
    return ServerResponse.build(server, STOPPED)
