"""The mods a modded server's players need: the list, then a .mrpack or a .zip
prepared in the background (ADR 0037)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import FileResponse

from minecontrol.api.deps import get_layout, get_remote, get_server_service
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.db.models import InstallState, Server, ServerModpack
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.share import ShareJobResponse, ShareRequest, ShareViewResponse
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.mod_share import MOD_KINDS, ModSharer, ShareFormat, ShareView, share_view
from minecontrol.services.modpack_installs import kept_pack
from minecontrol.services.remote import RemoteJson
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["servers"])

_MEDIA_TYPES = {
    ShareFormat.MRPACK: "application/x-modrinth-modpack+zip",
    ShareFormat.ZIP: "application/zip",
}
_NOT_SHAREABLE: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "server_not_found"},
    422: {"model": ErrorResponse, "description": "mods_not_supported, server_not_installed"},
}


def get_sharer(request: Request) -> ModSharer:
    sharer: ModSharer = request.app.state.sharer
    return sharer


SharerDep = Annotated[ModSharer, Depends(get_sharer)]
ServiceDep = Annotated[ServerService, Depends(get_server_service)]
LayoutDep = Annotated[DataLayout, Depends(get_layout)]
RemoteDep = Annotated[RemoteJson, Depends(get_remote)]


def _shareable(service: ServerService, server_id: str) -> Server:
    server = service.get(server_id)
    if server.software not in MOD_KINDS:
        raise RuleViolationError("mods_not_supported", "This server does not use mods.")
    if server.install_state is not InstallState.INSTALLED:
        raise RuleViolationError("server_not_installed", "This server's files are not installed.")
    return server


def _view(
    service: ServerService, layout: DataLayout, remote: RemoteJson, server: Server
) -> ShareView:
    has_pack = service.session.get(ServerModpack, server.id) is not None
    return share_view(
        layout.server_dir(server.id),
        server.software,
        minecraft=server.minecraft_version,
        loader_version=server.loader_version or "",
        remote=remote,
        pack=kept_pack(layout, server.id) if has_pack else None,
    )


@router.get(
    "/servers/{server_id}/share",
    summary="The mods the players need, as the share dialog offers them",
    responses=_NOT_SHAREABLE,
)
def get_share(
    server_id: ServerId, service: ServiceDep, layout: LayoutDep, remote: RemoteDep
) -> ShareViewResponse:
    server = _shareable(service, server_id)
    return ShareViewResponse.build(_view(service, layout, remote, server))


@router.post(
    "/servers/{server_id}/share",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Prepare the players' .mrpack or .zip (background)",
    responses={
        **_NOT_SHAREABLE,
        409: {"model": ErrorResponse, "description": "share_running"},
        422: {
            "model": ErrorResponse,
            "description": "mods_not_supported, server_not_installed, share_locked_mod",
        },
    },
)
def start_share(
    server_id: ServerId,
    body: ShareRequest,
    service: ServiceDep,
    layout: LayoutDep,
    remote: RemoteDep,
    sharer: SharerDep,
) -> ShareJobResponse:
    server = _shareable(service, server_id)
    view = _view(service, layout, remote, server)
    job = sharer.start(
        server.id, server.name, layout.server_dir(server.id), view, body.format, set(body.excluded)
    )
    return ShareJobResponse.build(job)


@router.get(
    "/servers/{server_id}/share/job",
    summary="The last preparation of the players' mods; null if none",
)
def get_share_job(server_id: ServerId, sharer: SharerDep) -> ShareJobResponse | None:
    job = sharer.job(server_id)
    return None if job is None else ShareJobResponse.build(job)


@router.get(
    "/servers/{server_id}/share/file",
    summary="The prepared .mrpack or .zip",
    response_class=FileResponse,
    responses={409: {"model": ErrorResponse, "description": "share_not_ready"}},
)
def download_share(server_id: ServerId, sharer: SharerDep) -> FileResponse:
    path = sharer.file(server_id)
    job = sharer.job(server_id)
    name = job.file_name if job is not None and job.file_name else path.name
    media_type = _MEDIA_TYPES[job.format] if job is not None else "application/zip"
    return FileResponse(path, media_type=media_type, filename=name)
