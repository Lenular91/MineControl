"""Mods of a Fabric, NeoForge or Forge server: list, enable, disable, delete, search,
install, update (ADR 0024, 0026, 0027).

The plugins' code and responses, on ``mods/``: each jar is read as the
server's loader reads it (``FABRIC_MODS``, ``NEOFORGE_MODS`` or ``FORGE_MODS``), with
Modrinth's mods for that loader as the only catalogue (``FABRIC_CATALOG``,
``NEOFORGE_CATALOG`` or ``FORGE_CATALOG``).
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query

from minecontrol.api.deps import get_remote, get_server_service
from minecontrol.api.v1.files import get_file_manager
from minecontrol.api.v1.plugins import installed_response, listing_response
from minecontrol.api.v1.servers import ServerId
from minecontrol.db.models import PluginSource, Server, ServerSoftware
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.plugins import (
    CatalogVersionResponse,
    ModPlayersResponse,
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
from minecontrol.services.forge_mods import FORGE_MODS
from minecontrol.services.mods import FABRIC_MODS, players_of
from minecontrol.services.neoforge_mods import NEOFORGE_MODS
from minecontrol.services.plugin_catalog import (
    FABRIC_CATALOG,
    FORGE_CATALOG,
    MAX_QUERY_LENGTH,
    NEOFORGE_CATALOG,
    CatalogTarget,
    PluginCatalog,
    PluginCategory,
    PluginSort,
    default_sort,
)
from minecontrol.services.plugin_installer import PluginInstaller
from minecontrol.services.plugins import AddonKind, PluginManager
from minecontrol.services.remote import RemoteJson
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["mods"])


_MOD_KINDS = {ServerSoftware.NEOFORGE: NEOFORGE_MODS, ServerSoftware.FORGE: FORGE_MODS}


def mods_kind(server: Server) -> AddonKind:
    """How this server's loader reads its mods: NeoForge's, Forge's, or Fabric's (also
    the answer for a Vanilla or Paper server, which has no mods)."""
    return _MOD_KINDS.get(server.software, FABRIC_MODS)


def get_mod_manager(
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    files: Annotated[FileManager, Depends(get_file_manager)],
) -> PluginManager:
    return PluginManager(service, files, mods_kind(service.get(server_id)))


_MOD_CATALOGS = {ServerSoftware.NEOFORGE: NEOFORGE_CATALOG, ServerSoftware.FORGE: FORGE_CATALOG}


def mods_catalog(server: Server) -> CatalogTarget:
    """Modrinth's mods for this server's loader: NeoForge's, Forge's, or Fabric's."""
    return _MOD_CATALOGS.get(server.software, FABRIC_CATALOG)


def get_mod_catalog(
    server_id: ServerId,
    remote: Annotated[RemoteJson, Depends(get_remote)],
    service: Annotated[ServerService, Depends(get_server_service)],
) -> PluginCatalog:
    return PluginCatalog(remote, mods_catalog(service.get(server_id)))


ModManagerDep = Annotated[PluginManager, Depends(get_mod_manager)]
ModCatalogDep = Annotated[PluginCatalog, Depends(get_mod_catalog)]


def get_mod_installer(manager: ModManagerDep, catalog: ModCatalogDep) -> PluginInstaller:
    return PluginInstaller(manager, catalog, catalog.remote.client)


ModInstallerDep = Annotated[PluginInstaller, Depends(get_mod_installer)]

_CHANGE_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "server_not_found, mod_not_found"},
    409: {
        "model": ErrorResponse,
        "description": "install_running, backup_running, server_files_in_use, file_exists",
    },
}
_NOT_MODDED: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse, "description": "mods_not_supported"},
}
_DOWNLOAD_ERRORS: dict[int | str, dict[str, Any]] = {
    503: {
        "model": ErrorResponse,
        "description": "source_unreachable, source_invalid, checksum_mismatch, package_invalid",
    },
}


@router.get(
    "/servers/{server_id}/mods",
    summary="Mods of a Fabric, NeoForge or Forge server, enabled or not, with what their jar says",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def list_mods(server_id: ServerId, manager: ModManagerDep) -> ServerPluginsResponse:
    return listing_response(manager, server_id, manager.view(server_id))


@router.put(
    "/servers/{server_id}/mods/state",
    summary="Enable or disable a mod (renamed .jar / .jar.disabled); applies at next start",
    responses={
        **_CHANGE_ERRORS,
        422: {
            "model": ErrorResponse,
            "description": "mods_not_supported, not_a_mod, invalid_path, server_not_installed",
        },
    },
)
def set_mod_state(
    server_id: ServerId, request: PluginStateRequest, manager: ModManagerDep
) -> ServerPluginsResponse:
    view = manager.set_enabled(server_id, request.file_name, enabled=request.enabled)
    return listing_response(manager, server_id, view)


@router.delete(
    "/servers/{server_id}/mods",
    summary="Delete a mod's jar, confirmed by its file name; its settings in config/ stay",
    responses={
        **_CHANGE_ERRORS,
        422: {
            "model": ErrorResponse,
            "description": "mods_not_supported, not_a_mod, invalid_path, confirmation_mismatch",
        },
    },
)
def delete_mod(
    server_id: ServerId,
    manager: ModManagerDep,
    file: Annotated[str, Query(min_length=1, max_length=255, description="The jar's name")],
    confirm: Annotated[str, Query(max_length=255, description="The same name, to confirm")],
) -> ServerPluginsResponse:
    return listing_response(manager, server_id, manager.delete(server_id, file, confirm=confirm))


@router.get(
    "/servers/{server_id}/mods/players",
    summary="What players need of each installed mod: nothing, optional, required…",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}, **_NOT_MODDED},
)
def mod_players(
    server_id: ServerId, manager: ModManagerDep, catalog: ModCatalogDep
) -> ModPlayersResponse:
    manager.require_supported(server_id)
    items, error_code = players_of(manager.view(server_id), catalog)
    return ModPlayersResponse(items=items, error_code=error_code)


@router.get(
    "/servers/{server_id}/mods/catalog",
    summary="Search Modrinth for mods a server runs, for its loader and version",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}, **_NOT_MODDED},
)
def search_mods(
    server_id: ServerId,
    manager: ModManagerDep,
    catalog: ModCatalogDep,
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
    "/servers/{server_id}/mods/catalog/{project_id}/versions",
    summary="Versions of a Modrinth mod for this server's loader and version, newest first",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, mod_project_not_found"},
        **_NOT_MODDED,
        503: {"model": ErrorResponse, "description": "source_unreachable, source_invalid"},
    },
)
def mod_versions(
    server_id: ServerId,
    project_id: Annotated[str, Path(min_length=1, max_length=64)],
    manager: ModManagerDep,
    catalog: ModCatalogDep,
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
    "/servers/{server_id}/mods/install",
    summary="Download a Modrinth mod version, verify its checksum and put it in mods/",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, mod_project_not_found, mod_version_not_found",
        },
        409: {
            "model": ErrorResponse,
            "description": "install_running, backup_running, file_exists, "
            "mod_already_installed, mod_already_present",
        },
        422: {
            "model": ErrorResponse,
            "description": "mods_not_supported, mod_not_installable, mod_too_large, "
            "mod_client_only, not_a_mod, server_not_installed, insufficient_disk_space",
        },
        **_DOWNLOAD_ERRORS,
    },
)
def install_mod(
    server_id: ServerId, request: PluginInstallRequest, installer: ModInstallerDep
) -> PluginInstallResponse:
    result = installer.install(server_id, request.source, request.project_id, request.version_id)
    return installed_response(installer, server_id, result)


@router.get(
    "/servers/{server_id}/mods/updates",
    summary="Check the mods MineControl installed for newer versions; nothing is changed",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}, **_NOT_MODDED},
)
def check_mod_updates(server_id: ServerId, installer: ModInstallerDep) -> PluginUpdatesResponse:
    checks = installer.check_updates(server_id)
    server = installer.manager.servers.get(server_id)
    return PluginUpdatesResponse.build(server_id, server.minecraft_version, checks)


@router.post(
    "/servers/{server_id}/mods/update",
    summary="Replace a mod MineControl installed by another verified version",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, mod_not_found, mod_project_not_found, "
            "mod_version_not_found",
        },
        409: {
            "model": ErrorResponse,
            "description": "install_running, backup_running, server_files_in_use, file_exists, "
            "mod_up_to_date, mod_mismatch",
        },
        422: {
            "model": ErrorResponse,
            "description": "mods_not_supported, mod_not_from_catalogue, mod_not_installable, "
            "mod_too_large, mod_client_only, not_a_mod, invalid_path",
        },
        **_DOWNLOAD_ERRORS,
    },
)
def update_mod(
    server_id: ServerId, request: PluginUpdateRequest, installer: ModInstallerDep
) -> PluginInstallResponse:
    result = installer.update(server_id, request.file_name, request.version_id)
    return installed_response(installer, server_id, result)
