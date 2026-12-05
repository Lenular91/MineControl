"""A server's server.properties: read and change it (ADR 0019)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from minecontrol.api.deps import (
    get_backups,
    get_layout,
    get_lifecycle,
    get_server_installer,
    get_server_service,
)
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.properties import ServerPropertiesRequest, ServerPropertiesResponse
from minecontrol.services.backups import BackupManager
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.property_editor import PropertyEditor
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["properties"])


def get_property_editor(
    service: Annotated[ServerService, Depends(get_server_service)],
    layout: Annotated[DataLayout, Depends(get_layout)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
    backups: Annotated[BackupManager, Depends(get_backups)],
) -> PropertyEditor:
    return PropertyEditor(service, layout, lifecycle, installer, backups)


EditorDep = Annotated[PropertyEditor, Depends(get_property_editor)]


@router.get(
    "/servers/{server_id}/properties",
    summary="The server's server.properties, key by key",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {"model": ErrorResponse, "description": "properties_unreadable"},
    },
)
def read_properties(server_id: ServerId, editor: EditorDep) -> ServerPropertiesResponse:
    view = editor.read(server_id)
    return ServerPropertiesResponse.build(
        server_id, editor.lifecycle.status(server_id).status, view
    )


@router.put(
    "/servers/{server_id}/properties",
    summary="Change keys of server.properties; they apply at the server's next start",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "server_starting, install_running, backup_running, server_files_in_use",
        },
        422: {
            "model": ErrorResponse,
            "description": "invalid_property_key, invalid_property_value, protected_property, "
            "too_many_property_changes, server_not_installed",
        },
    },
)
def update_properties(
    server_id: ServerId, request: ServerPropertiesRequest, editor: EditorDep
) -> ServerPropertiesResponse:
    view = editor.update(server_id, request.changes, request.remove)
    return ServerPropertiesResponse.build(
        server_id, editor.lifecycle.status(server_id).status, view
    )
