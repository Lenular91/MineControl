"""Background Java installations with progress, polled by the interface.

Jobs live in memory (single backend worker): after a restart, unfinished
installs are simply gone and their leftovers are cleaned at startup.
"""

import logging
import threading
import uuid
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime

import httpx2

from minecontrol.db.types import utc_now
from minecontrol.services.adoptium import JavaPackage
from minecontrol.services.errors import NotFoundError, ServiceError
from minecontrol.services.java_runtimes import (
    InstallCancelledError,
    InstallPhase,
    ManagedRuntime,
    RuntimeStore,
)

logger = logging.getLogger(__name__)

MAX_PARALLEL_INSTALLS = 2
KEPT_FINISHED_JOBS = 20
FINISHED = frozenset({InstallPhase.DONE, InstallPhase.FAILED, InstallPhase.CANCELLED})


@dataclass(frozen=True, slots=True)
class InstallJob:
    id: str
    major: int
    phase: InstallPhase
    downloaded_bytes: int
    total_bytes: int
    runtime_id: str | None
    error_code: str | None
    error_message: str | None
    created_at: datetime

    @property
    def finished(self) -> bool:
        return self.phase in FINISHED


class JavaInstaller:
    def __init__(
        self,
        store: RuntimeStore,
        client: httpx2.Client,
        resolve: Callable[[int], JavaPackage],
        *,
        on_installed: Callable[[ManagedRuntime], None] | None = None,
        max_workers: int = MAX_PARALLEL_INSTALLS,
    ) -> None:
        self.store = store
        self.client = client
        self.resolve = resolve
        self.on_installed = on_installed
        self._executor = ThreadPoolExecutor(max_workers, thread_name_prefix="java-install")
        self._lock = threading.Lock()
        self._jobs: OrderedDict[str, InstallJob] = OrderedDict()
        self._cancel: dict[str, threading.Event] = {}

    # ------------------------------------------------------------------ public

    def start(self, major: int) -> InstallJob:
        """Start installing the latest Temurin JRE for ``major`` (or join the running job)."""
        with self._lock:
            for job in self._jobs.values():
                if job.major == major and not job.finished:
                    return job
            job = InstallJob(
                id=uuid.uuid4().hex,
                major=major,
                phase=InstallPhase.QUEUED,
                downloaded_bytes=0,
                total_bytes=0,
                runtime_id=None,
                error_code=None,
                error_message=None,
                created_at=utc_now(),
            )
            self._jobs[job.id] = job
            self._cancel[job.id] = threading.Event()
            self._forget_old_jobs()
        self._executor.submit(self._run, job.id)
        return job

    def get(self, job_id: str) -> InstallJob:
        with self._lock:
            job = self._jobs.get(job_id)
        if job is None:
            raise NotFoundError("install_not_found", "This installation does not exist.")
        return job

    def list(self) -> list[InstallJob]:
        with self._lock:
            return list(reversed(self._jobs.values()))

    def cancel(self, job_id: str) -> InstallJob:
        job = self.get(job_id)
        if not job.finished:
            self._cancel[job_id].set()
        return self.get(job_id)

    def shutdown(self) -> None:
        with self._lock:
            for event in self._cancel.values():
                event.set()
        self._executor.shutdown(wait=True, cancel_futures=True)

    # ------------------------------------------------------------------ worker

    def _update(self, job_id: str, **changes: object) -> None:
        with self._lock:
            self._jobs[job_id] = replace(self._jobs[job_id], **changes)  # type: ignore[arg-type]

    def _run(self, job_id: str) -> None:
        cancel = self._cancel[job_id]
        major = self.get(job_id).major

        def progress(phase: InstallPhase, done: int, total: int) -> None:
            self._update(job_id, phase=phase, downloaded_bytes=done, total_bytes=total)

        try:
            if cancel.is_set():
                raise InstallCancelledError
            package = self.resolve(major)
            self._update(job_id, total_bytes=package.size)
            runtime = self.store.install(package, self.client, progress=progress, cancel=cancel)
        except InstallCancelledError:
            self._update(job_id, phase=InstallPhase.CANCELLED)
        except ServiceError as exc:
            logger.warning("Java %s installation failed: %s", major, exc.code)
            self._update(
                job_id, phase=InstallPhase.FAILED, error_code=exc.code, error_message=exc.message
            )
        except Exception:
            logger.exception("Java %s installation failed", major)
            self._update(
                job_id,
                phase=InstallPhase.FAILED,
                error_code="install_failed",
                error_message="The installation failed unexpectedly.",
            )
        else:
            self._update(job_id, phase=InstallPhase.DONE, runtime_id=runtime.id)
            if self.on_installed is not None:
                try:
                    self.on_installed(runtime)
                except Exception:
                    logger.exception("on_installed callback failed for %s", runtime.id)

    def _forget_old_jobs(self) -> None:
        finished = [job_id for job_id, job in self._jobs.items() if job.finished]
        for job_id in finished[: max(0, len(finished) - KEPT_FINISHED_JOBS)]:
            del self._jobs[job_id]
            self._cancel.pop(job_id, None)
