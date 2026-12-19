"""Servers made from a Modrinth modpack (ADR 0025)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from minecontrol.api.deps import (
    get_backups,
    get_fabric_catalog,
    get_forge_catalog,
    get_jar_resolver,
    get_java_selector,
    get_layout,
    get_mojang_catalog,
    get_neoforge_catalog,
    get_paper_catalog,
    get_remote,
    get_server_installer,
    get_server_service,
)
from minecontrol.core.paths import DataLayout
from minecontrol.db.models import ModpackOrigin, ServerSoftware
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.modpacks import (
    ModpackPreviewResponse,
    ModpackProjectResponse,
    ModpackSearchResponse,
    ModpackServerCreateRequest,
    ModpackUpdatePlanResponse,
    ModpackUpdateRequest,
    ModpackVersionListResponse,
    ModpackVersionResponse,
    ServerModpackResponse,
)
from minecontrol.schemas.servers import ServerInstallResponse, ServerResponse
from minecontrol.services.backups import BackupManager
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.errors import ConflictError, NotFoundError, RuleViolationError
from minecontrol.services.fabric import FabricCatalog
from minecontrol.services.forge import ForgeCatalog
from minecontrol.services.java_selection import JavaSelector
from minecontrol.services.lifecycle import STOPPED
from minecontrol.services.modpack_catalog import ModpackCatalog, ModpackLoader
from minecontrol.services.modpack_installs import (
    ModpackServers,
    ModpackUploads,
    UploadSource,
    check_pack_loader,
    kept_pack,
)
from minecontrol.services.modpack_updates import plan_for_server, server_modpack
from minecontrol.services.modpacks import MAX_ARCHIVE_BYTES, Modpack
from minecontrol.services.neoforge import NeoForgeCatalog
from minecontrol.services.paper import PaperCatalog
from minecontrol.services.plugin_catalog import PluginSort
from minecontrol.services.remote import RemoteJson
from minecontrol.services.server_creation import ServerCreation
from minecontrol.services.server_files import ServerJarResolver
from minecontrol.services.server_installs import INSTALLER_LOADERS, ServerInstaller
from minecontrol.services.servers import NewServer, ServerService

router = APIRouter(tags=["modpacks"])

UploadId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="Received pack")]
ProjectId = Annotated[str, Path(min_length=1, max_length=64, description="Modrinth project")]
VersionId = Annotated[str, Path(min_length=1, max_length=64, description="Modrinth version")]
_PACK_RULES = (
    "modpack_invalid, modpack_unsafe_path, modpack_untrusted_host, modpack_too_large, "
    "modpack_loader_unsupported"
)


def get_uploads(layout: Annotated[DataLayout, Depends(get_layout)]) -> ModpackUploads:
    return ModpackUploads(layout)


UploadsDep = Annotated[ModpackUploads, Depends(get_uploads)]


def get_modpack_catalog(remote: Annotated[RemoteJson, Depends(get_remote)]) -> ModpackCatalog:
    return ModpackCatalog(remote)


CatalogDep = Annotated[ModpackCatalog, Depends(get_modpack_catalog)]
FabricDep = Annotated[FabricCatalog, Depends(get_fabric_catalog)]
ResolverDep = Annotated[ServerJarResolver, Depends(get_jar_resolver)]
InstallerDep = Annotated[ServerInstaller, Depends(get_server_installer)]
_LOADER_NOT_FOUND = (
    "fabric_version_not_found, fabric_loader_not_found, neoforge_version_not_found, "
    "neoforge_build_not_found, forge_version_not_found, forge_build_not_found"
)


async def _preview(
    uploads: ModpackUploads,
    resolver: ServerJarResolver,
    installer: ServerInstaller,
    upload_id: str,
    pack: Modpack,
) -> ModpackPreviewResponse:
    """What a received pack holds; its game version and exact loader must be
    published, or the pack is forgotten at once."""
    try:
        await run_in_threadpool(check_pack_loader, resolver, installer.client, pack)
    except BaseException:
        uploads.discard(upload_id)
        raise
    return ModpackPreviewResponse.build(upload_id, uploads.source(upload_id), pack)


# ------------------------------------------------------------------ catalogue


@router.get(
    "/modpacks/catalog",
    summary="Search Modrinth's modpacks for Fabric, NeoForge and Forge",
    responses={503: {"model": ErrorResponse, "description": "source_unreachable"}},
)
def search_modpacks(
    catalog: CatalogDep,
    query: Annotated[str, Query(max_length=100)] = "",
    minecraft_version: Annotated[str | None, Query(pattern=r"^[0-9][0-9A-Za-z._-]{0,63}$")] = None,
    loader: Annotated[ModpackLoader | None, Query(description="Only this loader's")] = None,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
    sort: PluginSort | None = None,
) -> ModpackSearchResponse:
    result = catalog.search(
        query, minecraft_version=minecraft_version, loader=loader, offset=offset, sort=sort
    )
    return ModpackSearchResponse(
        items=[ModpackProjectResponse.build(project) for project in result.projects],
        total=result.total,
        offset=offset,
    )


@router.get(
    "/modpacks/catalog/{project_id}/versions",
    summary="A modpack's versions for Fabric, NeoForge and Forge (or one loader), newest first",
    responses={
        404: {"model": ErrorResponse, "description": "modpack_not_found"},
        503: {"model": ErrorResponse, "description": "source_unreachable"},
    },
)
def modpack_versions(
    project_id: ProjectId,
    catalog: CatalogDep,
    loader: Annotated[ModpackLoader | None, Query(description="Only this loader's")] = None,
) -> ModpackVersionListResponse:
    versions = catalog.versions(project_id, loader=loader)
    return ModpackVersionListResponse(
        project_id=project_id, items=[ModpackVersionResponse.build(item) for item in versions]
    )


@router.post(
    "/modpacks/catalog/{project_id}/versions/{version_id}/download",
    status_code=status.HTTP_201_CREATED,
    summary="Download a catalogue version (checked); answers with what it holds",
    responses={
        404: {
            "model": ErrorResponse,
            "description": f"modpack_not_found, {_LOADER_NOT_FOUND}",
        },
        422: {
            "model": ErrorResponse,
            "description": f"{_PACK_RULES}, modpack_not_installable, insufficient_disk_space",
        },
        503: {"model": ErrorResponse, "description": "source_unreachable, checksum_mismatch"},
    },
)
async def download_modpack(
    project_id: ProjectId,
    version_id: VersionId,
    catalog: CatalogDep,
    uploads: UploadsDep,
    resolver: ResolverDep,
    installer: InstallerDep,
) -> ModpackPreviewResponse:
    version = await run_in_threadpool(catalog.version, project_id, version_id)
    upload_id, pack = await run_in_threadpool(uploads.download, catalog.remote.client, version)
    return await _preview(uploads, resolver, installer, upload_id, pack)


# ------------------------------------------------------------------ files


@router.post(
    "/modpacks/uploads",
    status_code=status.HTTP_201_CREATED,
    summary="Send a .mrpack (the raw request body); answers with what it holds",
    responses={
        404: {
            "model": ErrorResponse,
            "description": _LOADER_NOT_FOUND,
        },
        422: {"model": ErrorResponse, "description": f"{_PACK_RULES}, insufficient_disk_space"},
        503: {"model": ErrorResponse, "description": "source_unreachable"},
    },
)
async def upload_modpack(
    request: Request,
    uploads: UploadsDep,
    resolver: ResolverDep,
    installer: InstallerDep,
    name: Annotated[str, Query(max_length=255, description="The file's name")] = "",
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
    source = UploadSource(ModpackOrigin.FILE, name)
    pack = await run_in_threadpool(uploads.finish, upload, source)
    return await _preview(uploads, resolver, installer, upload.upload_id, pack)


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
    summary="Create a server from a received .mrpack (Fabric, NeoForge or Forge, as the "
    "pack says) and install it (background)",
    responses={
        404: {
            "model": ErrorResponse,
            "description": f"modpack_upload_not_found, version_not_found, {_LOADER_NOT_FOUND}",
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
    fabric: FabricDep,
    neoforge: Annotated[NeoForgeCatalog, Depends(get_neoforge_catalog)],
    forge: Annotated[ForgeCatalog, Depends(get_forge_catalog)],
    java: Annotated[JavaSelector, Depends(get_java_selector)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
) -> ServerResponse:
    creation = ServerCreation(service, mojang, paper, fabric, java, neoforge, forge)
    server = ModpackServers(service.session, layout, creation, uploads).create(
        request.upload_id,
        NewServer(
            name=request.name,
            software=ServerSoftware.FABRIC,  # the pack's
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
    )
    installer.start(server.id)
    service.session.refresh(server)
    return ServerResponse.build(server, STOPPED, layout)


# ------------------------------------------------------------------ a server's pack

ServerId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="Server id")]


@router.get(
    "/servers/{server_id}/modpack",
    tags=["servers"],
    summary="The modpack a server was made from",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, server_has_no_modpack"}
    },
)
def get_server_modpack(
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    layout: Annotated[DataLayout, Depends(get_layout)],
) -> ServerModpackResponse:
    server = service.get(server_id)
    modpack = server_modpack(service.session, server.id)
    kept = kept_pack(layout, server.id)
    return ServerModpackResponse.build(modpack, kept.stat().st_size if kept.is_file() else None)


@router.get(
    "/servers/{server_id}/modpack/file",
    tags=["servers"],
    summary="The server's .mrpack, for the players to import in their launcher",
    response_class=FileResponse,
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, server_has_no_modpack, modpack_file_missing",
        }
    },
)
def download_server_modpack(
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    layout: Annotated[DataLayout, Depends(get_layout)],
) -> FileResponse:
    server = service.get(server_id)
    modpack = server_modpack(service.session, server.id)
    kept = kept_pack(layout, server.id)
    if not kept.is_file():
        raise NotFoundError("modpack_file_missing", "The modpack file of this server is missing.")
    return FileResponse(
        kept, media_type="application/x-modrinth-modpack+zip", filename=modpack.file_name
    )


_UPDATE_RULES = (
    "modpack_minecraft_change, modpack_other_pack, modpack_invalid, modpack_unsafe_path, "
    "modpack_untrusted_host, modpack_too_large, modpack_loader_unsupported, "
    "modpack_loader_change"
)


@router.post(
    "/servers/{server_id}/modpack/plan",
    tags=["servers"],
    summary="What updating the server's modpack to a received pack would change",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, server_has_no_modpack, modpack_upload_not_found, "
            f"{_LOADER_NOT_FOUND}",
        },
        409: {"model": ErrorResponse, "description": "modpack_not_installed"},
        422: {"model": ErrorResponse, "description": f"{_UPDATE_RULES}, java_not_installed"},
    },
)
def plan_modpack_update(
    server_id: ServerId,
    request: ModpackUpdateRequest,
    uploads: UploadsDep,
    layout: Annotated[DataLayout, Depends(get_layout)],
    service: Annotated[ServerService, Depends(get_server_service)],
    resolver: ResolverDep,
    installer: InstallerDep,
) -> ModpackUpdatePlanResponse:
    server = service.get(server_id)
    plan, pack = plan_for_server(service.session, layout, server, uploads, request.upload_id)
    if plan.loader_to != plan.loader_from:
        check_pack_loader(resolver, installer.client, pack)  # it must be published
        if server.software in INSTALLER_LOADERS:
            installer.installer_java(server.java_major)  # its installer runs on it
    return ModpackUpdatePlanResponse.build(plan)


@router.post(
    "/servers/{server_id}/modpack/update",
    status_code=status.HTTP_202_ACCEPTED,
    tags=["servers"],
    summary="Update the server's modpack (background, after a backup); "
    "follow it as an installation",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, server_has_no_modpack, modpack_upload_not_found",
        },
        409: {
            "model": ErrorResponse,
            "description": "server_running, install_running, backup_running, modpack_not_installed",
        },
        422: {"model": ErrorResponse, "description": f"{_UPDATE_RULES}, java_not_installed"},
    },
)
def update_server_modpack(
    server_id: ServerId,
    request: ModpackUpdateRequest,
    uploads: UploadsDep,
    layout: Annotated[DataLayout, Depends(get_layout)],
    service: Annotated[ServerService, Depends(get_server_service)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
    backups: Annotated[BackupManager, Depends(get_backups)],
) -> ServerInstallResponse:
    server = service.get(server_id)
    if service.open_run(server.id) is not None:
        raise ConflictError("server_running", "Stop the server first.")
    if backups.busy(server.id):
        raise ConflictError("backup_running", "Wait for the backup of this server to finish.")
    # Checked now, so that a refused update says why at once; checked again in the job.
    plan, _pack = plan_for_server(service.session, layout, server, uploads, request.upload_id)
    if plan.loader_to != plan.loader_from and server.software in INSTALLER_LOADERS:
        installer.installer_java(server.java_major)
    with backups.exclusive(server.id):
        job = installer.start_update(server.id, request.upload_id)
    return ServerInstallResponse(
        server_id=job.server_id,
        phase=job.phase,
        downloaded_bytes=job.downloaded_bytes,
        total_bytes=job.total_bytes,
        error_code=job.error_code,
        error_message=job.error_message,
        started_at=job.started_at,
    )
