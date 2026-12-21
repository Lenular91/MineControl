"""Worlds live under an existing server. A new copy never becomes active implicitly."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from minecontrol.api.deps import get_backups
from minecontrol.api.v1.files import ManagerDep
from minecontrol.api.v1.servers import ServerId
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.worlds import DuplicateWorldRequest, SelectWorldRequest, WorldCreated
from minecontrol.services.backup_archive import check_free_space
from minecontrol.services.backups import BackupManager
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.file_manager import MAX_UPLOAD_BYTES, too_large
from minecontrol.services.worlds import WorldLibrary, Worlds

router = APIRouter(
    prefix="/servers/{server_id}/worlds",
    tags=["worlds"],
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, world_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "world_in_use, world_busy, world_exists, world_changed, backup_running",
        },
        422: {
            "model": ErrorResponse,
            "description": "invalid_world_name, invalid_world_zip, insufficient_disk_space",
        },
    },
)


def get_worlds(
    files: ManagerDep, backups: Annotated[BackupManager, Depends(get_backups)]
) -> Worlds:
    return Worlds(files, backups)


WorldsDep = Annotated[Worlds, Depends(get_worlds)]


@router.get("", summary="Worlds and the configured folder for the next start")
def list_worlds(server_id: ServerId, manager: WorldsDep) -> WorldLibrary:
    return manager.list(server_id)


@router.post("/duplicate", status_code=201, summary="Copy a world to a new folder")
def duplicate_world(
    server_id: ServerId, manager: WorldsDep, body: DuplicateWorldRequest
) -> WorldCreated:
    ignored = manager.create(server_id, body.name, body.source)
    return WorldCreated(name=body.name, ignored_files=ignored)


@router.put("/current", status_code=204, summary="Choose an existing world for the next start")
def select_world(server_id: ServerId, manager: WorldsDep, body: SelectWorldRequest) -> Response:
    manager.select(server_id, body.name, body.expected_current)
    return Response(status_code=204)


@router.post("/import", status_code=201, summary="Import a Java map ZIP (raw request body)")
async def import_world(
    server_id: ServerId,
    manager: WorldsDep,
    request: Request,
    name: Annotated[str, Query(min_length=1, max_length=80)],
    size: Annotated[int, Query(ge=1)],
) -> WorldCreated:
    if size > MAX_UPLOAD_BYTES:
        raise too_large()
    await run_in_threadpool(manager.preflight, server_id, name, size)
    uploads = await run_in_threadpool(manager.uploads)
    package = uploads / f"{uuid.uuid4().hex}.world"
    try:
        received = checked = 0
        with package.open("xb") as file:
            async for chunk in request.stream():
                received += len(chunk)
                if received > size:
                    raise too_large()
                if received - checked >= 64 * 1024**2:
                    checked = received
                    await run_in_threadpool(check_free_space, uploads, size - received)
                await run_in_threadpool(file.write, chunk)
        if received != size:
            raise RuleViolationError("invalid_world_zip", "Incomplete world upload.")
        ignored = await run_in_threadpool(manager.create, server_id, name, package)
        return WorldCreated(name=name, ignored_files=ignored)
    finally:
        package.unlink(missing_ok=True)


class FkInstallRequest(BaseModel):
    source: str = Field(max_length=32)
    expected: str = Field(min_length=1, max_length=80)
    confirm: str | None = Field(default=None, max_length=64)


@router.post("/fk-install", status_code=201)
def install_fk_world(
    server_id: ServerId, manager: WorldsDep, body: FkInstallRequest
) -> WorldCreated:
    name = manager.install_fk(server_id, body.expected, body.source, body.confirm)
    return WorldCreated(name=name, ignored_files=0)
