"""A server's folder: browse it, read text files and download files (ADR 0019)."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse

from minecontrol.api.deps import get_layout, get_server_service
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.files import DirectoryResponse, FileContentResponse
from minecontrol.services.file_browser import (
    MAX_PATH_LENGTH,
    list_directory,
    read_text,
    readable_file,
)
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
