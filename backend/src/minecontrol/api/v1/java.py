"""Java runtimes: MineControl's own (installed from Adoptium) and detected ones.

Routes are synchronous (thread pool): detection reads the disk and the
registry, the overview may wait on Adoptium.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response, status
from sqlalchemy.orm import Session

from minecontrol.api.deps import (
    get_adoptium,
    get_java_installer,
    get_java_selector,
    get_runtime_store,
    get_session,
)
from minecontrol.db.models import EventLevel
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.java import (
    AvailableJava,
    DetectedJavaResponse,
    InstallJobResponse,
    InstallRequest,
    JavaOverview,
    ManagedRuntimeResponse,
)
from minecontrol.services.adoptium import AdoptiumCatalog
from minecontrol.services.errors import RuleViolationError, ServiceError, UnavailableError
from minecontrol.services.events import EventService
from minecontrol.services.java_detection import DetectedJava, JavaDetector
from minecontrol.services.java_installs import InstallJob, JavaInstaller
from minecontrol.services.java_runtimes import ManagedRuntime, RuntimeStore
from minecontrol.services.java_selection import JavaSelector

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/java", tags=["java"])

RuntimeId = Annotated[str, Path(pattern=r"^[a-z0-9][a-z0-9._-]{0,99}$")]
JobId = Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]


def _runtime(runtime: ManagedRuntime) -> ManagedRuntimeResponse:
    return ManagedRuntimeResponse(
        id=runtime.id,
        major=runtime.major,
        version=runtime.version,
        architecture=runtime.architecture,
        path=str(runtime.home),
        installed_at=runtime.installed_at,
    )


def _detected(java: DetectedJava) -> DetectedJavaResponse:
    return DetectedJavaResponse(
        path=str(java.home),
        version=java.version,
        major=java.major,
        vendor=java.vendor,
        architecture=java.architecture,
        sources=sorted(java.sources),
    )


def _job(job: InstallJob) -> InstallJobResponse:
    return InstallJobResponse(
        id=job.id,
        major=job.major,
        phase=job.phase,
        downloaded_bytes=job.downloaded_bytes,
        total_bytes=job.total_bytes,
        runtime_id=job.runtime_id,
        error_code=job.error_code,
        error_message=job.error_message,
        created_at=job.created_at,
    )


@router.get("", summary="Installed, available and detected Java runtimes")
def java_overview(
    store: Annotated[RuntimeStore, Depends(get_runtime_store)],
    adoptium: Annotated[AdoptiumCatalog, Depends(get_adoptium)],
    installer: Annotated[JavaInstaller, Depends(get_java_installer)],
) -> JavaOverview:
    runtimes = store.list()
    installed_majors = {runtime.major for runtime in runtimes}
    try:
        lts = adoptium.releases().lts
        adoptium_available = True
    except UnavailableError:
        lts, adoptium_available = (), False

    available: list[AvailableJava] = []
    for major in lts:
        version: str | None = None
        size: int | None = None
        try:
            package = adoptium.latest_jre(major)
            version, size = package.version, package.size
        except ServiceError:
            logger.info("No Temurin JRE information for Java %s", major)
        available.append(
            AvailableJava(
                major=major, version=version, size=size, installed=major in installed_majors
            )
        )

    detected = JavaDetector(excluded=[store.directory]).detect()
    return JavaOverview(
        runtimes=[_runtime(runtime) for runtime in runtimes],
        available=available,
        adoptium_available=adoptium_available,
        detected=[_detected(java) for java in detected],
        installs=[_job(job) for job in installer.list()],
    )


@router.post(
    "/installs",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Install the latest Temurin JRE of an LTS version (background)",
    responses={422: {"model": ErrorResponse, "description": "java_not_lts"}},
)
def start_install(
    request: InstallRequest,
    installer: Annotated[JavaInstaller, Depends(get_java_installer)],
    selector: Annotated[JavaSelector, Depends(get_java_selector)],
) -> InstallJobResponse:
    if request.major not in selector.lts_releases():
        raise RuleViolationError(
            "java_not_lts", "MineControl only installs long-term support (LTS) Java versions."
        )
    return _job(installer.start(request.major))


@router.get(
    "/installs/{job_id}",
    summary="Installation progress",
    responses={404: {"model": ErrorResponse, "description": "install_not_found"}},
)
def get_install(
    job_id: JobId, installer: Annotated[JavaInstaller, Depends(get_java_installer)]
) -> InstallJobResponse:
    return _job(installer.get(job_id))


@router.delete(
    "/installs/{job_id}",
    summary="Cancel an installation",
    responses={404: {"model": ErrorResponse, "description": "install_not_found"}},
)
def cancel_install(
    job_id: JobId, installer: Annotated[JavaInstaller, Depends(get_java_installer)]
) -> InstallJobResponse:
    return _job(installer.cancel(job_id))


@router.delete(
    "/runtimes/{runtime_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a MineControl Java runtime",
    responses={
        404: {"model": ErrorResponse, "description": "runtime_not_found"},
        409: {"model": ErrorResponse, "description": "runtime_in_use"},
        422: {"model": ErrorResponse, "description": "confirmation_mismatch"},
    },
)
def remove_runtime(
    runtime_id: RuntimeId,
    confirm: Annotated[str, Query(description="Repeat the runtime id to confirm", max_length=100)],
    store: Annotated[RuntimeStore, Depends(get_runtime_store)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    runtime = store.get(runtime_id)
    if confirm != runtime.id:
        raise RuleViolationError(
            "confirmation_mismatch", "Repeat the runtime id to confirm the removal."
        )
    store.remove(runtime.id)
    EventService(session).record(
        EventLevel.WARNING, "java.removed", f"Java {runtime.major} supprimé ({runtime.version})"
    )
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
