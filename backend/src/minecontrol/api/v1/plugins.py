"""Plugins of a Paper server: list, enable, disable and delete them (ADR 0020)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from minecontrol.api.deps import get_server_service
from minecontrol.api.v1.files import get_file_manager
from minecontrol.api.v1.servers import ServerId
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.plugins import PluginStateRequest, ServerPluginsResponse
from minecontrol.services.file_manager import FileManager
from minecontrol.services.plugins import PluginManager, PluginsView
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["plugins"])


def get_plugin_manager(
    service: Annotated[ServerService, Depends(get_server_service)],
    files: Annotated[FileManager, Depends(get_file_manager)],
) -> PluginManager:
    return PluginManager(service, files)


ManagerDep = Annotated[PluginManager, Depends(get_plugin_manager)]

_CHANGE_ERRORS: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "server_not_found, plugin_not_found"},
    409: {
        "model": ErrorResponse,
        "description": "install_running, backup_running, server_files_in_use, file_exists",
    },
}


def _response(manager: PluginManager, server_id: str, view: PluginsView) -> ServerPluginsResponse:
    status = manager.files.lifecycle.status(server_id).status
    return ServerPluginsResponse.build(server_id, status, view)


@router.get(
    "/servers/{server_id}/plugins",
    summary="Plugins of a Paper server, enabled or not, with what their jar says",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def list_plugins(server_id: ServerId, manager: ManagerDep) -> ServerPluginsResponse:
    return _response(manager, server_id, manager.view(server_id))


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
    return _response(manager, server_id, view)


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
    return _response(manager, server_id, manager.delete(server_id, file, confirm=confirm))
