"""Exporting a server to a file and importing it on another PC (ADR 0035)."""

import shutil
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from minecontrol.api.deps import get_layout, get_lifecycle
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.transfer import ExportJobResponse, ImportJobResponse
from minecontrol.services.backup_archive import FREE_SPACE_MARGIN
from minecontrol.services.backup_live import ConsoleSaver
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.file_manager import UPLOADS_DIR
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.server_export import ServerExporter
from minecontrol.services.server_import import ServerImporter

router = APIRouter(tags=["servers"])

JobId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$", description="Import id")]
_CHECK_EVERY = 64 * 1024 * 1024  # free space checked again while the file arrives


def get_exporter(request: Request) -> ServerExporter:
    exporter: ServerExporter = request.app.state.exporter
    return exporter


def get_importer(request: Request) -> ServerImporter:
    importer: ServerImporter = request.app.state.importer
    return importer


ExporterDep = Annotated[ServerExporter, Depends(get_exporter)]
ImporterDep = Annotated[ServerImporter, Depends(get_importer)]


def _no_space() -> RuleViolationError:
    return RuleViolationError("insufficient_disk_space", "Not enough free disk space.")


@router.post(
    "/servers/import",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Send a .minecontrol.zip (the raw request body) and import it as a new server",
    responses={422: {"model": ErrorResponse, "description": "insufficient_disk_space"}},
)
async def import_server(
    request: Request,
    importer: ImporterDep,
    layout: Annotated[DataLayout, Depends(get_layout)],
    size: Annotated[int, Query(ge=1, description="The file's size, to check the free space")],
) -> ImportJobResponse:
    uploads = layout.cache_dir / UPLOADS_DIR
    uploads.mkdir(parents=True, exist_ok=True)
    # The file, then its backups copied out of it: twice its size.
    if shutil.disk_usage(uploads).free < 2 * size + FREE_SPACE_MARGIN:
        raise _no_space()
    package = uploads / f"{uuid.uuid4().hex}.import"
    try:
        received = checked = 0
        with package.open("wb") as file:
            async for chunk in request.stream():
                received += len(chunk)
                if received - checked >= _CHECK_EVERY:
                    checked = received
                    if shutil.disk_usage(uploads).free < FREE_SPACE_MARGIN:
                        raise _no_space()
                await run_in_threadpool(file.write, chunk)
    except BaseException:
        package.unlink(missing_ok=True)  # cut short: nothing is imported
        raise
    return ImportJobResponse.build(importer.start(package))


@router.get(
    "/servers/import/{job_id}",
    summary="Progress of an import",
    responses={404: {"model": ErrorResponse, "description": "import_not_found"}},
)
def get_import(job_id: JobId, importer: ImporterDep) -> ImportJobResponse:
    return ImportJobResponse.build(importer.job(job_id))


@router.post(
    "/servers/{server_id}/export",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Export the server to a file: a fresh backup, then the file (background)",
    responses={
        404: {"model": ErrorResponse, "description": "server_not_found"},
        409: {
            "model": ErrorResponse,
            "description": "export_running, backup_running, server_not_installed, "
            "server_not_running, server_stopping, console_unavailable",
        },
    },
)
def export_server(
    server_id: ServerId,
    lifecycle: Annotated[Lifecycle, Depends(get_lifecycle)],
    exporter: ExporterDep,
    world_only: bool = False,
) -> ExportJobResponse:
    server = lifecycle.servers.get(server_id)
    job = exporter.start(
        server,
        status=lambda: lifecycle.status(server_id).status,
        saver=ConsoleSaver(lifecycle.processes),
        world_only=world_only,
    )
    return ExportJobResponse.build(job)


@router.get(
    "/servers/{server_id}/export",
    summary="The server's last export; null if none",
)
def get_export(server_id: ServerId, exporter: ExporterDep) -> ExportJobResponse | None:
    job = exporter.job(server_id)
    return None if job is None else ExportJobResponse.build(job)


@router.get(
    "/servers/{server_id}/export/file",
    summary="Download the personal server transfer or the map-only ZIP",
    response_class=FileResponse,
    responses={409: {"model": ErrorResponse, "description": "export_not_ready"}},
)
def download_export(
    server_id: ServerId, exporter: ExporterDep, world_only: bool = False
) -> FileResponse:
    path = exporter.file(server_id, world_only=world_only)
    job = exporter.job(server_id)
    name = job.file_name if job is not None and job.file_name else path.name
    return FileResponse(path, media_type="application/zip", filename=name)
