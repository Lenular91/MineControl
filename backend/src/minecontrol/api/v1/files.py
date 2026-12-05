"""A server's folder: browse it, read text files and download files (ADR 0019)."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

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
from minecontrol.schemas.files import (
    DirectoryResponse,
    FileContentResponse,
    FileWriteRequest,
    FolderCreateRequest,
    RenameRequest,
)
from minecontrol.services.backups import BackupManager
from minecontrol.services.file_browser import (
    MAX_PATH_LENGTH,
    list_directory,
    read_text,
    readable_file,
)
from minecontrol.services.file_manager import MAX_UPLOAD_BYTES, FileManager, too_large
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["files"])

FilePath = Annotated[
    str,
    Query(
        max_length=MAX_PATH_LENGTH,
        description='Relative to the server folder, / separated; "" for the folder itself',
        examples=["config/paper-global.yml"],
    ),
]

_PATH_ERRORS = "invalid_path, link_not_followed, server_not_installed"


def get_server_dir(
    server_id: ServerId,
    service: Annotated[ServerService, Depends(get_server_service)],
    layout: Annotated[DataLayout, Depends(get_layout)],
) -> Path:
    service.get(server_id)
    return layout.server_dir(server_id)


ServerDir = Annotated[Path, Depends(get_server_dir)]


@router.get(
    "/servers/{server_id}/files",
    summary="The entries of a folder of the server",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, file_not_found"},
        409: {"model": ErrorResponse, "description": "server_files_in_use"},
        422: {"model": ErrorResponse, "description": f"{_PATH_ERRORS}, not_a_directory"},
    },
)
def list_files(
    server_id: ServerId, server_dir: ServerDir, path: FilePath = ""
) -> DirectoryResponse:
    return DirectoryResponse.build(server_id, list_directory(server_dir, path))


@router.get(
    "/servers/{server_id}/files/content",
    summary="A text file of the server, up to 1 MiB",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, file_not_found"},
        409: {"model": ErrorResponse, "description": "server_files_in_use"},
        422: {
            "model": ErrorResponse,
            "description": f"{_PATH_ERRORS}, not_a_file, file_too_large, file_not_text",
        },
    },
)
def read_file(server_id: ServerId, server_dir: ServerDir, path: FilePath) -> FileContentResponse:
    return FileContentResponse.build(server_id, read_text(server_dir, path))


@router.get(
    "/servers/{server_id}/files/download",
    summary="Any file of the server, as an attachment",
    response_class=FileResponse,
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, file_not_found"},
        409: {"model": ErrorResponse, "description": "server_files_in_use"},
        422: {"model": ErrorResponse, "description": f"{_PATH_ERRORS}, not_a_file"},
    },
)
def download_file(server_dir: ServerDir, path: FilePath) -> FileResponse:
    file = readable_file(server_dir, path)
    # Always an attachment, never rendered: an .html file of the server must not
    # run in MineControl's origin.
    return FileResponse(
        file,
        media_type="application/octet-stream",
        filename=file.name,
        headers={"X-Content-Type-Options": "nosniff"},
    )


def get_file_manager(
    service: Annotated[ServerService, Depends(get_server_service)],
    layout: Annotated[DataLayout, Depends(get_layout)],
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
    backups: Annotated[BackupManager, Depends(get_backups)],
) -> FileManager:
    return FileManager(service, layout, lifecycle, installer, backups)


ManagerDep = Annotated[FileManager, Depends(get_file_manager)]

_WRITE_CONFLICTS = "install_running, backup_running, world_in_use, server_files_in_use"
_WRITE_RULES = f"{_PATH_ERRORS}, protected_file"


@router.put(
    "/servers/{server_id}/files/content",
    summary="Save a text file, over the version read, or create it",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, file_not_found"},
        409: {
            "model": ErrorResponse,
            "description": f"{_WRITE_CONFLICTS}, file_changed, file_exists",
        },
        422: {
            "model": ErrorResponse,
            "description": f"{_WRITE_RULES}, not_a_file, file_too_large, file_not_text, "
            "file_not_encodable",
        },
    },
)
def write_file(
    server_id: ServerId, request: FileWriteRequest, manager: ManagerDep
) -> FileContentResponse:
    text = manager.write_text(server_id, request.path, request.content, request.base_version)
    return FileContentResponse.build(server_id, text)


@router.post(
    "/servers/{server_id}/files/folders",
    status_code=status.HTTP_201_CREATED,
    summary="Create a folder; answers with its parent folder",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, file_not_found"},
        409: {"model": ErrorResponse, "description": f"{_WRITE_CONFLICTS}, file_exists"},
        422: {"model": ErrorResponse, "description": _WRITE_RULES},
    },
)
def create_folder(
    server_id: ServerId, request: FolderCreateRequest, manager: ManagerDep
) -> DirectoryResponse:
    return DirectoryResponse.build(server_id, manager.create_folder(server_id, request.path))


@router.post(
    "/servers/{server_id}/files/rename",
    summary="Rename a file or folder in its folder; answers with that folder",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, file_not_found"},
        409: {"model": ErrorResponse, "description": f"{_WRITE_CONFLICTS}, file_exists"},
        422: {"model": ErrorResponse, "description": _WRITE_RULES},
    },
)
def rename_entry(
    server_id: ServerId, request: RenameRequest, manager: ManagerDep
) -> DirectoryResponse:
    listing = manager.rename(server_id, request.path, request.new_name)
    return DirectoryResponse.build(server_id, listing)


@router.delete(
    "/servers/{server_id}/files",
    summary="Delete a file, or a folder with its content; confirmed by repeating its name",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, file_not_found"},
        409: {"model": ErrorResponse, "description": _WRITE_CONFLICTS},
        422: {"model": ErrorResponse, "description": f"{_WRITE_RULES}, confirmation_mismatch"},
    },
)
def delete_entry(
    server_id: ServerId,
    manager: ManagerDep,
    path: FilePath,
    confirm: Annotated[str, Query(max_length=255, description="The entry's name")],
) -> DirectoryResponse:
    return DirectoryResponse.build(server_id, manager.delete(server_id, path, confirm=confirm))


@router.post(
    "/servers/{server_id}/files/upload",
    status_code=status.HTTP_201_CREATED,
    summary="Send a file (the raw request body) into a folder; answers with that folder",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, file_not_found"},
        409: {"model": ErrorResponse, "description": f"{_WRITE_CONFLICTS}, file_exists"},
        422: {
            "model": ErrorResponse,
            "description": f"{_WRITE_RULES}, not_a_file, file_too_large, insufficient_disk_space",
        },
    },
)
async def upload_file(
    server_id: ServerId,
    request: Request,
    manager: ManagerDep,
    name: Annotated[str, Query(min_length=1, max_length=255, description="The file's name")],
    folder: FilePath = "",
    overwrite: Annotated[bool, Query(description="Replace a file of the same name")] = False,
) -> DirectoryResponse:
    length = request.headers.get("content-length", "")
    size = int(length) if length.isdigit() else None
    upload = await run_in_threadpool(
        manager.begin_upload, server_id, folder, name, overwrite=overwrite, size=size
    )
    try:
        received = 0
        with upload.temporary.open("wb") as file:
            async for chunk in request.stream():
                received += len(chunk)
                if received > MAX_UPLOAD_BYTES:
                    raise too_large()
                await run_in_threadpool(file.write, chunk)
    except BaseException:
        upload.temporary.unlink(missing_ok=True)  # cut short: nothing reaches the server
        raise
    listing = await run_in_threadpool(manager.finish_upload, upload)
    return DirectoryResponse.build(server_id, listing)
