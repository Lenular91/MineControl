"""The diagnosis of a running server: its speed, its memory, what is wrong (ADR 0104)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from minecontrol import __version__
from minecontrol.api.deps import (
    SessionDep,
    get_layout,
    get_lifecycle,
    get_runtime_store,
    get_server_service,
)
from minecontrol.api.v1.servers import ServerId
from minecontrol.core.paths import DataLayout
from minecontrol.db.models import ServerSoftware, VitalsLevel
from minecontrol.db.types import utc_now
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.vitals import (
    AnomalyResponse,
    GcResponse,
    HeapResponse,
    InstalledVersionResponse,
    SlowdownResponse,
    VitalsChecksResponse,
    VitalsDetailsResponse,
    VitalsResponse,
    VitalsSampleResponse,
    VitalsSettingsModel,
)
from minecontrol.services.java_runtimes import RuntimeStore
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.mod_share import MOD_KINDS
from minecontrol.services.plugins import PAPER_PLUGINS
from minecontrol.services.servers import ServerService
from minecontrol.services.vitals import Missing, Reading, VitalsSampler
from minecontrol.services.vitals_checks import VitalsChecks
from minecontrol.services.vitals_details import VitalsDetails

router = APIRouter(tags=["vitals"])
_NOT_FOUND = {"model": ErrorResponse, "description": "server_not_found"}
ServersDep = Annotated[ServerService, Depends(get_server_service)]
LifecycleDep = Annotated[Lifecycle, Depends(get_lifecycle)]


def get_vitals(request: Request) -> VitalsSampler:
    sampler: VitalsSampler = request.app.state.vitals
    return sampler


def get_details(request: Request) -> VitalsDetails:
    details: VitalsDetails = request.app.state.vitals_details
    return details


VitalsDep = Annotated[VitalsSampler, Depends(get_vitals)]


def _heap(reading: Reading, maximum: int) -> HeapResponse | None:
    last = reading.samples[-1] if reading.samples else None
    if last is not None and last.heap is not None:
        return HeapResponse(
            used_bytes=last.heap.used,
            committed_bytes=last.heap.committed,
            maximum_bytes=last.heap.maximum,
            measured_at=last.at,
            after_cleaning=False,
        )
    if reading.gc is None or reading.gc.last is None:
        return None
    return HeapResponse(
        used_bytes=reading.gc.last.after,
        committed_bytes=reading.gc.last.committed,
        maximum_bytes=maximum,
        measured_at=reading.gc.last.at,
        after_cleaning=True,
    )


@router.get(
    "/servers/{server_id}/vitals",
    summary="The speed and the memory of a server, and its slowdowns",
    responses={404: _NOT_FOUND},
)
def server_vitals(
    server_id: ServerId,
    session: SessionDep,
    servers: ServersDep,
    lifecycle: LifecycleDep,
    vitals: VitalsDep,
) -> VitalsResponse:
    server = servers.get(server_id)
    view = lifecycle.status(server_id)
    config = vitals.config(server_id)
    process = view.process
    reading = None if process is None else vitals.reading(server_id, process.pid)
    why: Missing | None = None
    if config.level is VitalsLevel.OFF:
        why, reading = Missing.OFF, None
    elif process is None:
        why = Missing.STOPPED
    elif reading is None:
        why = Missing.WAITING
    heap = None if reading is None else _heap(reading, server.memory_max_mb * 2**20)
    uptime = 0.0 if process is None else (utc_now() - process.started_at).total_seconds()
    return VitalsResponse(
        server_id=server_id,
        status=view.status,
        settings=VitalsSettingsModel.build(config),
        ticks_missing=why if reading is None else reading.missing,
        tick_state=None if reading is None else reading.state,
        target_tps=None if reading is None else reading.target_tps,
        samples=[]
        if reading is None
        else [VitalsSampleResponse.build(sample) for sample in reading.samples],
        heap=heap,
        heap_missing=None if heap else why if reading is None else reading.heap_missing,
        gc=GcResponse.build(reading.gc, uptime) if reading and reading.gc else None,
        gc_missing=why if reading is None else reading.gc_missing,
        slowdowns=[SlowdownResponse.build(row) for row in vitals.slowdowns(session, server_id)],
    )


@router.put(
    "/servers/{server_id}/vitals/settings",
    summary="What to measure, how often, and what counts as slow",
    responses={404: _NOT_FOUND},
)
def set_vitals_settings(
    server_id: ServerId, body: VitalsSettingsModel, servers: ServersDep, vitals: VitalsDep
) -> VitalsSettingsModel:
    servers.get(server_id)
    vitals.configure(server_id, body.config())
    return VitalsSettingsModel.build(vitals.config(server_id))


@router.get(
    "/servers/{server_id}/vitals/details",
    summary="Chunks and entities of each world, arenas and their wake times, asked now",
    responses={404: _NOT_FOUND},
)
def server_vitals_details(
    server_id: ServerId,
    servers: ServersDep,
    lifecycle: LifecycleDep,
    details: Annotated[VitalsDetails, Depends(get_details)],
) -> VitalsDetailsResponse:
    server = servers.get(server_id)
    process = lifecycle.status(server_id).process
    pid = None if process is None else process.pid
    return VitalsDetailsResponse.build(details.read(server_id, pid, minigames=server.minigames))


@router.get(
    "/servers/{server_id}/vitals/checks",
    summary="What is wrong with a server, and the versions installed on it",
    responses={404: _NOT_FOUND},
)
def server_vitals_checks(
    server_id: ServerId,
    session: SessionDep,
    servers: ServersDep,
    lifecycle: LifecycleDep,
    vitals: VitalsDep,
    layout: Annotated[DataLayout, Depends(get_layout)],
    runtimes: Annotated[RuntimeStore, Depends(get_runtime_store)],
) -> VitalsChecksResponse:
    server = servers.get(server_id)
    process = lifecycle.status(server_id).process
    reading = None if process is None else vitals.reading(server_id, process.pid)
    kinds = {ServerSoftware.PAPER: PAPER_PLUGINS, **MOD_KINDS}
    checks = VitalsChecks(session, layout, utc_now).read(
        server, kinds.get(server.software), reading
    )
    java = [runtime for runtime in runtimes.list() if runtime.major == server.java_major]
    newest = max(java, key=lambda runtime: runtime.installed_at, default=None)
    return VitalsChecksResponse(
        anomalies=[AnomalyResponse.build(anomaly) for anomaly in checks.anomalies],
        minecontrol_version=__version__,
        minecraft_version=server.minecraft_version,
        software=server.software.value,
        software_build=server.software_build,
        loader_version=server.loader_version,
        java_major=server.java_major,
        java_version=None if newest is None else newest.version,
        minigames_revision=checks.minigames_installed,
        minigames_available=checks.minigames_available,
        plugins=[InstalledVersionResponse.build(plugin) for plugin in checks.plugins],
    )
