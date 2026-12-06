"""Plugins of a Paper server: list, enable, disable, delete, search, install, update (ADR 0020)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query

from minecontrol.api.deps import get_remote, get_server_service
from minecontrol.api.v1.files import get_file_manager
from minecontrol.api.v1.servers import ServerId
from minecontrol.db.models import PluginSource
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.plugins import (
    CatalogDependencyResponse,
    CatalogVersionResponse,
    PluginInstallRequest,
    PluginInstallResponse,
    PluginSearchResponse,
    PluginStateRequest,
    PluginUpdateRequest,
    PluginUpdatesResponse,
    PluginVersionsResponse,
    ServerPluginsResponse,
)
from minecontrol.services.file_manager import FileManager
from minecontrol.services.plugin_catalog import (
    MAX_QUERY_LENGTH,
    PluginCatalog,
    PluginCategory,
    PluginSort,
    default_sort,
)
from minecontrol.services.plugin_installer import InstallResult, PluginInstaller
from minecontrol.services.plugins import PluginManager, PluginsView
from minecontrol.services.remote import RemoteJson
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["plugins"])


def get_plugin_manager(
    service: Annotated[ServerService, Depends(get_server_service)],
    files: Annotated[FileManager, Depends(get_file_manager)],
) -> PluginManager:
    return PluginManager(service, files)


def get_plugin_catalog(remote: Annotated[RemoteJson, Depends(get_remote)]) -> PluginCatalog:
    return PluginCatalog(remote)


ManagerDep = Annotated[PluginManager, Depends(get_plugin_manager)]
CatalogDep = Annotated[PluginCatalog, Depends(get_plugin_catalog)]

_CHANGE_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "server_not_found, plugin_not_found"},
    409: {
        "model": ErrorResponse,
        "description": "install_running, backup_running, server_files_in_use, file_exists",
    },
}


def listing_response(
    manager: PluginManager, server_id: str, view: PluginsView
) -> ServerPluginsResponse:
    status = manager.files.lifecycle.status(server_id).status
    return ServerPluginsResponse.build(server_id, status, view)


@router.get(
    "/servers/{server_id}/plugins",
    summary="Plugins of a Paper server, enabled or not, with what their jar says",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def list_plugins(server_id: ServerId, manager: ManagerDep) -> ServerPluginsResponse:
    return listing_response(manager, server_id, manager.view(server_id))


@router.put(
    "/servers/{server_id}/plugins/state",
    summary="Enable or disable a plugin (renamed .jar / .jar.disabled); applies at next start",
    responses={
        **_CHANGE_ERRORS,
        422: {
            "model": ErrorResponse,
            "description": "plugins_not_supported, not_a_plugin, invalid_path, "
            "server_not_installed",
        },
    },
)
def set_plugin_state(
    server_id: ServerId, request: PluginStateRequest, manager: ManagerDep
) -> ServerPluginsResponse:
    view = manager.set_enabled(server_id, request.file_name, enabled=request.enabled)
    return listing_response(manager, server_id, view)


@router.delete(
    "/servers/{server_id}/plugins",
    summary="Delete a plugin's jar, confirmed by its file name; its settings folder stays",
    responses={
        **_CHANGE_ERRORS,
        422: {
            "model": ErrorResponse,
            "description": "plugins_not_supported, not_a_plugin, invalid_path, "
            "confirmation_mismatch",
        },
    },
)
def delete_plugin(
    server_id: ServerId,
    manager: ManagerDep,
    file: Annotated[str, Query(min_length=1, max_length=255, description="The jar's name")],
    confirm: Annotated[str, Query(max_length=255, description="The same name, to confirm")],
) -> ServerPluginsResponse:
    return listing_response(manager, server_id, manager.delete(server_id, file, confirm=confirm))


_NOT_PAPER: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse, "description": "plugins_not_supported"},
}


@router.get(
    "/servers/{server_id}/plugins/catalog",
    summary="Search Modrinth and Hangar for plugins for this Paper server's version",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        **_NOT_PAPER,
    },
)
def search_plugins(
    server_id: ServerId,
    manager: ManagerDep,
    catalog: CatalogDep,
    query: Annotated[str, Query(max_length=MAX_QUERY_LENGTH)] = "",
    source: Annotated[list[PluginSource] | None, Query(description="Both when omitted")] = None,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
    category: Annotated[PluginCategory | None, Query(description="All when omitted")] = None,
    sort: Annotated[
        PluginSort | None, Query(description="Relevance with a query, downloads without")
    ] = None,
) -> PluginSearchResponse:
    server = manager.require_supported(server_id)
    sources = list(dict.fromkeys(source)) if source else list(PluginSource)
    sort = sort or default_sort(query)
    results = catalog.search(
        query,
        server.minecraft_version,
        sources=sources,
        offset=offset,
        category=category,
        sort=sort,
    )
    return PluginSearchResponse.build(
        server.minecraft_version, offset, results, category=category, sort=sort
    )


@router.get(
    "/servers/{server_id}/plugins/catalog/{source}/{project_id}/versions",
    summary="Versions of a catalogue plugin for this Paper server's version, newest first",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, plugin_project_not_found"},
        **_NOT_PAPER,
        503: {"model": ErrorResponse, "description": "source_unreachable, source_invalid"},
    },
)
def plugin_versions(
    server_id: ServerId,
    source: PluginSource,
    project_id: Annotated[str, Path(min_length=1, max_length=64)],
    manager: ManagerDep,
    catalog: CatalogDep,
) -> PluginVersionsResponse:
    server = manager.require_supported(server_id)
    versions = catalog.versions(source, project_id, server.minecraft_version)
    return PluginVersionsResponse(
        source=source,
        project_id=project_id,
        minecraft_version=server.minecraft_version,
        items=[CatalogVersionResponse.build(version) for version in versions],
    )


def get_plugin_installer(manager: ManagerDep, catalog: CatalogDep) -> PluginInstaller:
    return PluginInstaller(manager, catalog, catalog.remote.client)


InstallerDep = Annotated[PluginInstaller, Depends(get_plugin_installer)]


@router.post(
    "/servers/{server_id}/plugins/install",
    summary="Download a catalogue version, verify its checksum and put it in plugins/",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, plugin_project_not_found, plugin_version_not_found",
        },
        409: {
            "model": ErrorResponse,
            "description": "install_running, backup_running, file_exists, "
            "plugin_already_installed, plugin_already_present",
        },
        422: {
            "model": ErrorResponse,
            "description": "plugins_not_supported, plugin_not_installable, plugin_too_large, "
            "not_a_plugin, server_not_installed, insufficient_disk_space",
        },
        503: {
            "model": ErrorResponse,
            "description": "source_unreachable, source_invalid, checksum_mismatch, package_invalid",
        },
    },
)
def install_plugin(
    server_id: ServerId, request: PluginInstallRequest, installer: InstallerDep
) -> PluginInstallResponse:
    result = installer.install(server_id, request.source, request.project_id, request.version_id)
    return installed_response(installer, server_id, result)


@router.get(
    "/servers/{server_id}/plugins/updates",
    summary="Check the plugins MineControl installed for newer versions; nothing is changed",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        **_NOT_PAPER,
    },
)
def check_plugin_updates(server_id: ServerId, installer: InstallerDep) -> PluginUpdatesResponse:
    checks = installer.check_updates(server_id)
    server = installer.manager.servers.get(server_id)
    return PluginUpdatesResponse.build(server_id, server.minecraft_version, checks)


@router.post(
    "/servers/{server_id}/plugins/update",
    summary="Replace a plugin MineControl installed by another verified version",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, plugin_not_found, plugin_project_not_found, "
            "plugin_version_not_found",
        },
        409: {
            "model": ErrorResponse,
            "description": "install_running, backup_running, server_files_in_use, file_exists, "
            "plugin_up_to_date, plugin_mismatch",
        },
        422: {
            "model": ErrorResponse,
            "description": "plugins_not_supported, plugin_not_from_catalogue, "
            "plugin_not_installable, plugin_too_large, not_a_plugin, invalid_path",
        },
        503: {
            "model": ErrorResponse,
            "description": "source_unreachable, source_invalid, checksum_mismatch, package_invalid",
        },
    },
)
def update_plugin(
    server_id: ServerId, request: PluginUpdateRequest, installer: InstallerDep
) -> PluginInstallResponse:
    result = installer.update(server_id, request.file_name, request.version_id)
    return installed_response(installer, server_id, result)


def installed_response(
    installer: PluginInstaller, server_id: str, result: InstallResult
) -> PluginInstallResponse:
    listing = listing_response(installer.manager, server_id, result.view)
    return PluginInstallResponse(
        **listing.model_dump(),
        installed=result.file_name,
        missing_dependencies=[
            CatalogDependencyResponse(name=item.name, project_id=item.project_id)
            for item in result.missing_dependencies
        ],
    )
