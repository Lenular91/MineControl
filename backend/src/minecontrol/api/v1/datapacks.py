"""Datapacks of a server's world, from Modrinth (ADR 0034)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Request

from minecontrol.api.deps import get_lifecycle, get_mojang_catalog, get_remote, get_server_service
from minecontrol.api.v1.files import get_file_manager
from minecontrol.api.v1.servers import ServerId
from minecontrol.db.models import PluginSource
from minecontrol.schemas.datapacks import (
    DatapackInstallRequest,
    DatapackInstallResponse,
    DatapackStateRequest,
    DatapackUpdateRequest,
    DatapackUpdatesResponse,
    ServerDatapacksResponse,
)
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.plugins import (
    CatalogVersionResponse,
    PluginSearchResponse,
    PluginVersionsResponse,
)
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.datapack_changes import DatapackChanges
from minecontrol.services.datapack_installer import DatapackInstaller, DatapackInstallResult
from minecontrol.services.datapacks import DatapackManager, DatapacksView, list_datapacks
from minecontrol.services.errors import ConflictError, RuleViolationError, ServiceError
from minecontrol.services.file_manager import FileManager
from minecontrol.services.lifecycle import Lifecycle, ServerStatus
from minecontrol.services.plugin_catalog import (
    DATAPACK_CATALOG,
    MAX_QUERY_LENGTH,
    PluginCatalog,
    PluginCategory,
    PluginSort,
    default_sort,
)
from minecontrol.services.remote import RemoteJson
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["datapacks"])

RELOAD = "reload"


def get_datapack_manager(
    service: Annotated[ServerService, Depends(get_server_service)],
    files: Annotated[FileManager, Depends(get_file_manager)],
    catalog: Annotated[MojangCatalog, Depends(get_mojang_catalog)],
) -> DatapackManager:
    def released(version_id: str) -> Any:
        try:
            return catalog.version(version_id).version.released_at
        except ServiceError:
            return None  # unknown or offline: not called too old

    return DatapackManager(service, files, released)


def get_datapack_catalog(remote: Annotated[RemoteJson, Depends(get_remote)]) -> PluginCatalog:
    return PluginCatalog(remote, DATAPACK_CATALOG)


def get_datapack_changes(request: Request) -> DatapackChanges:
    changes: DatapackChanges = request.app.state.datapack_changes
    return changes


ManagerDep = Annotated[DatapackManager, Depends(get_datapack_manager)]
CatalogDep = Annotated[PluginCatalog, Depends(get_datapack_catalog)]
ChangesDep = Annotated[DatapackChanges, Depends(get_datapack_changes)]


def get_datapack_installer(manager: ManagerDep, catalog: CatalogDep) -> DatapackInstaller:
    return DatapackInstaller(manager, catalog, catalog.remote.client)


InstallerDep = Annotated[DatapackInstaller, Depends(get_datapack_installer)]

_CHANGE_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "server_not_found, datapack_not_found"},
    409: {
        "model": ErrorResponse,
        "description": "install_running, backup_running, server_files_in_use, file_exists",
    },
}
_NOT_SUPPORTED: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse, "description": "datapacks_not_supported"},
}
_DOWNLOAD_ERRORS: dict[int | str, dict[str, Any]] = {
    503: {
        "model": ErrorResponse,
        "description": "source_unreachable, source_invalid, checksum_mismatch",
    },
}


def _status(manager: DatapackManager, server_id: str) -> ServerStatus:
    return manager.files.lifecycle.status(server_id).status


def _listing(
    manager: DatapackManager, changes: DatapackChanges, server_id: str, view: DatapacksView
) -> ServerDatapacksResponse:
    return ServerDatapacksResponse.build(
        server_id, _status(manager, server_id), view, changes.pending(server_id)
    )


def _note(
    manager: DatapackManager, changes: DatapackChanges, server_id: str, *, worldgen: bool
) -> None:
    """A change made while the server runs waits for a reload, or a restart."""
    if _status(manager, server_id) is not ServerStatus.STOPPED:
        changes.changed(server_id, worldgen=worldgen)


def _worldgen(manager: DatapackManager, server_id: str, file_name: str) -> bool:
    packs = list_datapacks(manager.files.layout.server_dir(server_id))
    return any(pack.file_name == file_name and pack.worldgen for pack in packs)


def _installed(
    manager: DatapackManager,
    changes: DatapackChanges,
    server_id: str,
    result: DatapackInstallResult,
) -> DatapackInstallResponse:
    _note(manager, changes, server_id, worldgen=result.worldgen)
    listing = _listing(manager, changes, server_id, result.view)
    return DatapackInstallResponse.from_result(listing, result)


@router.get(
    "/servers/{server_id}/datapacks",
    summary="Datapacks of the server's world, enabled or not, and changes waiting for a reload",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def list_server_datapacks(
    server_id: ServerId, manager: ManagerDep, changes: ChangesDep
) -> ServerDatapacksResponse:
    return _listing(manager, changes, server_id, manager.view(server_id))


@router.put(
    "/servers/{server_id}/datapacks/state",
    summary="Enable or disable a datapack (.zip.disabled, or moved to datapacks-disabled/)",
    responses={
        **_CHANGE_ERRORS,
        422: {
            "model": ErrorResponse,
            "description": "datapacks_not_supported, invalid_path, server_not_installed",
        },
    },
)
def set_datapack_state(
    server_id: ServerId, request: DatapackStateRequest, manager: ManagerDep, changes: ChangesDep
) -> ServerDatapacksResponse:
    worldgen = _worldgen(manager, server_id, request.file_name)
    view = manager.set_enabled(server_id, request.file_name, enabled=request.enabled)
    _note(manager, changes, server_id, worldgen=worldgen)
    return _listing(manager, changes, server_id, view)


@router.delete(
    "/servers/{server_id}/datapacks",
    summary="Delete a datapack, confirmed by its name",
    responses={
        **_CHANGE_ERRORS,
        422: {
            "model": ErrorResponse,
            "description": "datapacks_not_supported, invalid_path, confirmation_mismatch",
        },
    },
)
def delete_datapack(
    server_id: ServerId,
    manager: ManagerDep,
    changes: ChangesDep,
    file: Annotated[str, Query(min_length=1, max_length=255, description="The pack's name")],
    confirm: Annotated[str, Query(max_length=255, description="The same name, to confirm")],
) -> ServerDatapacksResponse:
    worldgen = _worldgen(manager, server_id, file)
    view = manager.delete(server_id, file, confirm=confirm)
    _note(manager, changes, server_id, worldgen=worldgen)
    return _listing(manager, changes, server_id, view)


@router.post(
    "/servers/{server_id}/datapacks/reload",
    summary="Apply datapack changes to the running server (reload)",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "server_not_running, server_stopping, datapacks_need_restart",
        },
        **_NOT_SUPPORTED,
    },
)
def reload_datapacks(
    server_id: ServerId,
    manager: ManagerDep,
    changes: ChangesDep,
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
) -> ServerDatapacksResponse:
    manager.require_supported(server_id)
    pending = changes.pending(server_id)
    if pending is not None and pending.worldgen:
        raise ConflictError(
            "datapacks_need_restart", "World generation changed: restart the server."
        )
    lifecycle.send_internal(server_id, RELOAD)
    changes.clear(server_id)
    return _listing(manager, changes, server_id, manager.view(server_id))


@router.get(
    "/servers/{server_id}/datapacks/catalog",
    summary="Search Modrinth for datapacks of this server's Minecraft version",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}, **_NOT_SUPPORTED},
)
def search_datapacks(
    server_id: ServerId,
    manager: ManagerDep,
    catalog: CatalogDep,
    query: Annotated[str, Query(max_length=MAX_QUERY_LENGTH)] = "",
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
    category: Annotated[PluginCategory | None, Query(description="All when omitted")] = None,
    sort: Annotated[
        PluginSort | None, Query(description="Relevance with a query, downloads without")
    ] = None,
) -> PluginSearchResponse:
    server = manager.require_supported(server_id)
    sort = sort or default_sort(query)
    results = catalog.search(
        query,
        server.minecraft_version,
        sources=[PluginSource.MODRINTH],
        offset=offset,
        category=category,
        sort=sort,
    )
    return PluginSearchResponse.build(
        server.minecraft_version, offset, results, category=category, sort=sort
    )


@router.get(
    "/servers/{server_id}/datapacks/catalog/{project_id}/versions",
    summary="Datapack versions of a Modrinth project for this Minecraft version, newest first",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, datapack_project_not_found",
        },
        **_NOT_SUPPORTED,
        503: {"model": ErrorResponse, "description": "source_unreachable, source_invalid"},
    },
)
def datapack_versions(
    server_id: ServerId,
    project_id: Annotated[str, Path(min_length=1, max_length=64)],
    manager: ManagerDep,
    catalog: CatalogDep,
) -> PluginVersionsResponse:
    server = manager.require_supported(server_id)
    versions = catalog.versions(PluginSource.MODRINTH, project_id, server.minecraft_version)
    return PluginVersionsResponse(
        source=PluginSource.MODRINTH,
        project_id=project_id,
        minecraft_version=server.minecraft_version,
        items=[CatalogVersionResponse.build(version) for version in versions],
    )


@router.post(
    "/servers/{server_id}/datapacks/install",
    summary="Download a Modrinth datapack, verify its checksum and put it in datapacks/",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, datapack_project_not_found, "
            "datapack_version_not_found",
        },
        409: {
            "model": ErrorResponse,
            "description": "install_running, backup_running, file_exists, "
            "datapack_already_installed",
        },
        422: {
            "model": ErrorResponse,
            "description": "datapacks_not_supported, datapack_not_installable, "
            "datapack_too_large, not_a_datapack, server_not_installed, insufficient_disk_space",
        },
        **_DOWNLOAD_ERRORS,
    },
)
def install_datapack(
    server_id: ServerId,
    request: DatapackInstallRequest,
    installer: InstallerDep,
    changes: ChangesDep,
) -> DatapackInstallResponse:
    if request.source is not PluginSource.MODRINTH:
        raise RuleViolationError("datapack_source_not_supported", "Datapacks come from Modrinth.")
    result = installer.install(server_id, request.project_id, request.version_id)
    return _installed(installer.manager, changes, server_id, result)


@router.get(
    "/servers/{server_id}/datapacks/updates",
    summary="Check the datapacks MineControl installed for newer versions; nothing is changed",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}, **_NOT_SUPPORTED},
)
def check_datapack_updates(server_id: ServerId, installer: InstallerDep) -> DatapackUpdatesResponse:
    checks = installer.check_updates(server_id)
    server = installer.manager.servers.get(server_id)
    return DatapackUpdatesResponse.build(server_id, server.minecraft_version, checks)


@router.post(
    "/servers/{server_id}/datapacks/update",
    summary="Replace a datapack MineControl installed by another verified version",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, datapack_not_found, datapack_version_not_found",
        },
        409: {
            "model": ErrorResponse,
            "description": "install_running, backup_running, server_files_in_use, file_exists, "
            "datapack_up_to_date",
        },
        422: {
            "model": ErrorResponse,
            "description": "datapacks_not_supported, datapack_not_from_catalogue, "
            "datapack_not_installable, datapack_too_large, not_a_datapack",
        },
        **_DOWNLOAD_ERRORS,
    },
)
def update_datapack(
    server_id: ServerId,
    request: DatapackUpdateRequest,
    installer: InstallerDep,
    changes: ChangesDep,
) -> DatapackInstallResponse:
    result = installer.update(server_id, request.file_name, request.version_id)
    return _installed(installer.manager, changes, server_id, result)
