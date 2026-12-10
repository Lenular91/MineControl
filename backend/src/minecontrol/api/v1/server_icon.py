"""The server's icon in Minecraft's multiplayer list (ADR 0040)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from minecontrol.api.deps import get_lifecycle, get_server_service
from minecontrol.api.v1.servers import LayoutDep, ServerId
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.servers import ServerResponse
from minecontrol.services.errors import NotFoundError
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.server_icon import (
    MAX_ICON_BYTES,
    delete_icon,
    icon_path,
    icon_too_large,
    save_icon,
)
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["servers"])

ServiceDep = Annotated[ServerService, Depends(get_server_service)]


@router.get(
    "/servers/{server_id}/icon",
    summary="The server's icon (PNG, 64 x 64)",
    response_class=FileResponse,
    responses={404: {"model": ErrorResponse, "description": "server_not_found, icon_not_found"}},
)
def get_server_icon(server_id: ServerId, service: ServiceDep, layout: LayoutDep) -> FileResponse:
    service.get(server_id)
    path = icon_path(layout.server_dir(server_id))
    if not path.is_file():
        raise NotFoundError("icon_not_found", "This server has no icon.")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-cache"})


@router.put(
    "/servers/{server_id}/icon",
    summary="Set the server's icon from an image (made 64 x 64); seen at the next start",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        422: {"model": ErrorResponse, "description": "invalid_icon, icon_too_large"},
    },
)
async def put_server_icon(
    server_id: ServerId,
    request: Request,
    service: ServiceDep,
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    layout: LayoutDep,
) -> ServerResponse:
    server = await run_in_threadpool(service.get, server_id)
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_ICON_BYTES:
        raise icon_too_large()
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_ICON_BYTES:
            raise icon_too_large()
    await run_in_threadpool(save_icon, layout.server_dir(server_id), bytes(data))
    view = await run_in_threadpool(lifecycle.status, server_id)
    return ServerResponse.build(server, view, layout)


@router.delete(
    "/servers/{server_id}/icon",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove the server's icon",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def delete_server_icon(server_id: ServerId, service: ServiceDep, layout: LayoutDep) -> Response:
    service.get(server_id)
    delete_icon(layout.server_dir(server_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
