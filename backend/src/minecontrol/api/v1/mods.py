"""Mods of a Fabric server: list, enable, disable, delete (ADR 0024).

The plugins' code and responses, on ``mods/`` (``FABRIC_MODS``).
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from minecontrol.api.deps import get_server_service
from minecontrol.api.v1.files import get_file_manager
from minecontrol.api.v1.servers import ServerId
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.plugins import PluginStateRequest, ServerPluginsResponse
from minecontrol.services.file_manager import FileManager
from minecontrol.services.mods import FABRIC_MODS
from minecontrol.services.plugins import PluginManager, PluginsView
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["mods"])


def get_mod_manager(
    service: Annotated[ServerService, Depends(get_server_service)],
    files: Annotated[FileManager, Depends(get_file_manager)],
) -> PluginManager:
    return PluginManager(service, files, FABRIC_MODS)


ModManagerDep = Annotated[PluginManager, Depends(get_mod_manager)]

_CHANGE_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "server_not_found, mod_not_found"},
    409: {
        "model": ErrorResponse,
        "description": "install_running, backup_running, server_files_in_use, file_exists",
    },
}


def _response(manager: PluginManager, server_id: str, view: PluginsView) -> ServerPluginsResponse:
    status = manager.files.lifecycle.status(server_id).status
    return ServerPluginsResponse.build(server_id, status, view)


@router.get(
    "/servers/{server_id}/mods",
    summary="Mods of a Fabric server, enabled or not, with what their jar says",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def list_mods(server_id: ServerId, manager: ModManagerDep) -> ServerPluginsResponse:
    return _response(manager, server_id, manager.view(server_id))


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
    return _response(manager, server_id, view)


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
    return _response(manager, server_id, manager.delete(server_id, file, confirm=confirm))
