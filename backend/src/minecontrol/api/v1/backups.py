"""Backups of a server: list, create, download, restore and delete (ADR 0018)."""

import re
import unicodedata
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status
from fastapi.responses import FileResponse

from minecontrol.api.deps import SessionDep, get_backups, get_lifecycle, get_server_service
from minecontrol.api.v1.servers import ServerId
from minecontrol.db.models import BackupKind
from minecontrol.schemas.backups import (
    BackupCreateRequest,
    BackupJobResponse,
    BackupListResponse,
    BackupResponse,
    BackupScheduleRequest,
    BackupScheduleResponse,
)
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.services.backup_live import ConsoleSaver
from minecontrol.services.backup_schedule import ScheduleService
from minecontrol.services.backups import BackupManager, BackupService
from minecontrol.services.errors import NotFoundError
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.servers import ServerService

router = APIRouter(tags=["backups"])

BackupId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="Backup id")]


@router.get(
    "/servers/{server_id}/backups",
    summary="Backups of a server, newest first, and the one in progress",
    responses={404: {"model": ErrorResponse, "description": "server_not_found"}},
)
def list_backups(
    server_id: ServerId,
    session: SessionDep,
    service: Annotated[ServerService, Depends(get_server_service)],
    backups: Annotated[BackupManager, Depends(get_backups)],
) -> BackupListResponse:
    service.get(server_id)
    items = BackupService(session).list(server_id)
    job = backups.job(server_id)
    return BackupListResponse(
        items=[BackupResponse.build(backup) for backup in items],
        total_bytes=sum(backup.size_bytes for backup in items),
        job=BackupJobResponse.build(job) if job else None,
        schedule=BackupScheduleResponse.build(ScheduleService(session).get(server_id)),
    )


@router.put(
    "/servers/{server_id}/backups/schedule",
    summary="Automatic backups of a server: interval and how many to keep",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        422: {"model": ErrorResponse, "description": "invalid_backup_interval"},
    },
)
def set_schedule(
    server_id: ServerId, request: BackupScheduleRequest, session: SessionDep
) -> BackupScheduleResponse:
    schedule = ScheduleService(session).set(server_id, request.interval_hours, request.keep)
    return BackupScheduleResponse.build(schedule)


@router.post(
    "/servers/{server_id}/backups",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Back up a server's folder in the background; a running one saves first",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "backup_running, server_not_installed, server_not_running "
            "(starting), server_stopping, console_unavailable (orphan)",
        },
    },
)
def create_backup(
    server_id: ServerId,
    request: BackupCreateRequest,
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    backups: Annotated[BackupManager, Depends(get_backups)],
) -> BackupJobResponse:
    server = lifecycle.servers.get(server_id)
    job = backups.start(
        server,
        BackupKind.MANUAL,
        request.label,
        status=lambda: lifecycle.status(server_id).status,
        saver=ConsoleSaver(lifecycle.processes),
    )
    return BackupJobResponse.build(job)


@router.get(
    "/servers/{server_id}/backups/{backup_id}/download",
    summary="The backup's .zip archive",
    response_class=FileResponse,
    responses={404: {"model": ErrorResponse, "description": "backup_not_found"}},
)
def download_backup(
    server_id: ServerId,
    backup_id: BackupId,
    session: SessionDep,
    backups: Annotated[BackupManager, Depends(get_backups)],
) -> FileResponse:
    backup = BackupService(session).get(server_id, backup_id)
    path = backups.archive(backup)
    if not path.is_file():
        raise NotFoundError("backup_file_missing", "The archive of this backup is missing.")
    name = f"{_ascii(backup.server.name)}-{backup.created_at:%Y%m%d-%H%M%S}.zip"
    return FileResponse(path, media_type="application/zip", filename=name)


@router.post(
    "/servers/{server_id}/backups/{backup_id}/restore",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Replace a stopped server's folder by a backup, after backing it up",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found, backup_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "server_running, backup_running, server_not_installed, "
            "backup_version_mismatch",
        },
        422: {"model": ErrorResponse, "description": "confirmation_mismatch"},
    },
)
def restore_backup(
    server_id: ServerId,
    backup_id: BackupId,
    confirm: Annotated[str, Query(description="Repeat the server name to confirm", max_length=64)],
    session: SessionDep,
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    backups: Annotated[BackupManager, Depends(get_backups)],
) -> BackupJobResponse:
    server = lifecycle.servers.get(server_id)
    backup = BackupService(session).get(server_id, backup_id)
    job = backups.restore(
        server,
        backup,
        confirm_name=confirm,
        status=lambda: lifecycle.status(server_id).status,
    )
    return BackupJobResponse.build(job)


@router.delete(
    "/servers/{server_id}/backups/{backup_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a backup and its archive",
    responses={
        404: {"model": ErrorResponse, "description": "backup_not_found"},
        409: {"model": ErrorResponse, "description": "backup_in_use"},
        422: {"model": ErrorResponse, "description": "confirmation_mismatch"},
    },
)
def delete_backup(
    server_id: ServerId,
    backup_id: BackupId,
    confirm: Annotated[str, Query(description="Repeat the backup id to confirm", max_length=64)],
    session: SessionDep,
    backups: Annotated[BackupManager, Depends(get_backups)],
) -> Response:
    backups.delete(session, server_id, backup_id, confirm=confirm)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _ascii(name: str) -> str:
    """A file name any system accepts: "Île Été" → "Ile-Ete"."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", plain).strip("-.") or "server"
