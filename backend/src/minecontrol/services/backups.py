"""Backups of a server's folder, made in the background (ADR 0018).

A stopped server is copied as it is. A running one, if MineControl started it
and it is ready, first writes its worlds and stops saving until the copy
ends (``backup_live``). One backup at a time per server. While it runs, the
server can be neither started, changed nor deleted (it can still be stopped,
which makes a backup of a running server fail): ``exclusive`` gives the lifecycle and the
management the same lock the backup takes to begin, so a start and a backup
can never overlap. The progress lives in memory; a backup becomes a row of
``backups`` only once its archive is complete.
"""

import logging
import shutil
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout, resolve_within
from minecontrol.db.database import Database
from minecontrol.db.models import Backup, BackupKind, EventLevel, InstallState, Server
from minecontrol.db.types import utc_now
from minecontrol.services.backup_archive import (
    PARTIAL_SUFFIX,
    BackupCancelledError,
    check_free_space,
    source_files,
    write_archive,
)
from minecontrol.services.backup_live import ConsoleSaver
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
)
from minecontrol.services.events import EventService
from minecontrol.services.lifecycle import ServerStatus

logger = logging.getLogger(__name__)

MAX_PARALLEL_BACKUPS = 1  # disk bound: one at a time is as fast overall


class BackupPhase(StrEnum):
    QUEUED = "queued"
    SAVING = "saving"  # the running server writes its worlds to disk first
    ARCHIVING = "archiving"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


FINISHED = frozenset({BackupPhase.DONE, BackupPhase.FAILED, BackupPhase.CANCELLED})


@dataclass(frozen=True, slots=True)
class BackupJob:
    server_id: str
    kind: BackupKind
    phase: BackupPhase
    done_bytes: int
    total_bytes: int
    backup_id: str | None  # once done
    error_code: str | None
    error_message: str | None
    started_at: datetime

    @property
    def finished(self) -> bool:
        return self.phase in FINISHED


@dataclass(frozen=True, slots=True)
class _Request:
    server_id: str
    server_name: str
    software: str
    minecraft_version: str
    kind: BackupKind
    label: str | None
    saver: ConsoleSaver | None  # the server runs: its saves are paused
    pid: int | None  # ... and this is its process


def _size_text(size: int) -> str:
    return f"{size / 2**20:.0f} Mo" if size >= 2**20 else f"{max(size // 1024, 1)} Ko"


class BackupManager:
    def __init__(
        self, database: Database, layout: DataLayout, *, max_workers: int = MAX_PARALLEL_BACKUPS
    ) -> None:
        self.database = database
        self.layout = layout
        self._executor = ThreadPoolExecutor(max_workers, thread_name_prefix="backup")
        self._lock = threading.RLock()
        self._jobs: dict[str, BackupJob] = {}
        self._cancel: dict[str, threading.Event] = {}

    # ------------------------------------------------------------------ public

    def directory(self, server_id: str) -> Path:
        return resolve_within(self.layout.backups_dir, server_id)

    def archive(self, backup: Backup) -> Path:
        return self.directory(backup.server_id) / f"{backup.id}.zip"

    def start(
        self,
        server: Server,
        kind: BackupKind,
        label: str | None,
        *,
        status: Callable[[], ServerStatus],
        saver: ConsoleSaver,
    ) -> BackupJob:
        """Back up a server, stopped or up and ready (its saves are then paused)."""
        with self._lock:
            self._ensure_idle(server.id)
            if server.install_state is not InstallState.INSTALLED:
                raise ConflictError(
                    "server_not_installed", "This server's files are not installed."
                )
            running = _check_status(status())
            pid = saver.pid(server.id) if running else None
            if running and pid is None:  # a process MineControl does not drive, or gone
                raise ConflictError("server_not_running", "This server is not ready.")
            job = BackupJob(
                server_id=server.id,
                kind=kind,
                phase=BackupPhase.QUEUED,
                done_bytes=0,
                total_bytes=0,
                backup_id=None,
                error_code=None,
                error_message=None,
                started_at=utc_now(),
            )
            self._jobs[server.id] = job
            self._cancel[server.id] = threading.Event()
        request = _Request(
            server.id,
            server.name,
            server.software.value,
            server.minecraft_version,
            kind,
            label,
            saver if running else None,
            pid,
        )
        self._executor.submit(self._run, request)
        return job

    def job(self, server_id: str) -> BackupJob | None:
        with self._lock:
            return self._jobs.get(server_id)

    def busy(self, server_id: str) -> bool:
        job = self.job(server_id)
        return job is not None and not job.finished

    @contextmanager
    def exclusive(self, server_id: str) -> Iterator[None]:
        """No backup of this server may begin during the block, nor be running."""
        with self._lock:
            self._ensure_idle(server_id)
            yield

    def delete(self, session: Session, server_id: str, backup_id: str, *, confirm: str) -> None:
        """Destructive: the caller repeats the backup's id to confirm."""
        backup = BackupService(session).get(server_id, backup_id)
        if confirm.strip().casefold() != backup.id:
            raise RuleViolationError(
                "confirmation_mismatch", "Repeat the backup's id to confirm the deletion."
            )
        path = self.archive(backup)
        try:
            path.unlink(missing_ok=True)
        except PermissionError as exc:
            raise ConflictError(
                "backup_in_use", "This backup is being read by another program: retry later."
            ) from exc
        EventService(session).record(
            EventLevel.INFO,
            "backup.deleted",
            f"Sauvegarde du {backup.created_at.astimezone():%d/%m/%Y %H:%M} "
            f"de « {backup.server.name} » "
            "supprimée",
            backup.server,
        )
        session.delete(backup)
        session.commit()

    def forget(self, server_id: str) -> None:
        """The server was deleted: its backups go with it."""
        with self._lock:
            job = self._jobs.get(server_id)
            if job is not None and job.finished:
                del self._jobs[server_id]
                self._cancel.pop(server_id, None)
        shutil.rmtree(self.directory(server_id), ignore_errors=True)

    def cleanup(self) -> None:
        """At startup: archives cut short by a stop of MineControl are removed."""
        root = self.layout.backups_dir
        if root.is_dir():
            for leftover in root.glob(f"*/*{PARTIAL_SUFFIX}"):
                leftover.unlink(missing_ok=True)

    def shutdown(self) -> None:
        with self._lock:
            for event in self._cancel.values():
                event.set()
        self._executor.shutdown(wait=True, cancel_futures=True)

    # ------------------------------------------------------------------ worker

    def _ensure_idle(self, server_id: str) -> None:
        if self.busy(server_id):
            raise ConflictError("backup_running", "Wait for the backup of this server to finish.")

    def _update(self, server_id: str, **changes: object) -> None:
        with self._lock:
            self._jobs[server_id] = replace(self._jobs[server_id], **changes)  # type: ignore[arg-type]

    def _run(self, request: _Request) -> None:
        server_id = request.server_id
        cancel = self._cancel[server_id]
        try:
            if cancel.is_set():
                raise BackupCancelledError
            if request.saver is None:
                self._archive(request, cancel)
                return
            self._update(server_id, phase=BackupPhase.SAVING)
            try:
                request.saver.pause(server_id, cancel)
                self._archive(request, cancel)
            finally:
                request.saver.resume(server_id)
        except BackupCancelledError:
            self._finish(request, BackupPhase.CANCELLED, None, None)
        except ServiceError as exc:
            logger.warning("Backup of server %s failed: %s", server_id, exc.code)
            self._finish(request, BackupPhase.FAILED, exc.code, exc.message)
        except Exception:
            logger.exception("Backup of server %s failed", server_id)
            self._finish(request, BackupPhase.FAILED, "backup_failed", "The backup failed.")

    def _archive(self, request: _Request, cancel: threading.Event) -> None:
        server_id = request.server_id
        files = source_files(self.layout.server_dir(server_id))
        total = sum(file.size for file in files)
        self._update(server_id, phase=BackupPhase.ARCHIVING, total_bytes=total)
        directory = self.directory(server_id)
        directory.mkdir(parents=True, exist_ok=True)
        check_free_space(directory, total)
        backup = Backup(
            server_id=server_id,
            kind=request.kind,
            label=request.label,
            minecraft_version=request.minecraft_version,
            running=request.saver is not None,
        )
        target = directory / f"{backup.id}.zip"
        result = write_archive(
            files,
            target,
            {
                "server_id": server_id,
                "server_name": request.server_name,
                "software": request.software,
                "minecraft_version": request.minecraft_version,
                "kind": request.kind.value,
                "running": backup.running,
                "created_at": backup.created_at.isoformat(),
            },
            cancel=cancel,
            progress=lambda done: self._update(server_id, done_bytes=done),
        )
        if request.saver is not None and request.saver.pid(server_id) != request.pid:
            # Stopped (and maybe started again) during the copy: it saved its
            # worlds meanwhile, so the archive may mix old and new files.
            target.unlink(missing_ok=True)
            raise ConflictError("server_stopped", "The server stopped during the backup.")
        backup.size_bytes = result.size_bytes
        backup.file_count = result.file_count
        backup.sha256 = result.sha256
        self._save(request, backup)
        self._update(server_id, phase=BackupPhase.DONE, backup_id=backup.id)

    def _save(self, request: _Request, backup: Backup) -> None:
        with self.database.session() as session:
            server = session.get(Server, request.server_id)
            if server is None:  # deleted meanwhile (cannot happen: deletion waits)
                self.archive(backup).unlink(missing_ok=True)
                raise ConflictError("server_not_found", "This server no longer exists.")
            session.add(backup)
            EventService(session).record(
                EventLevel.INFO,
                "backup.created",
                f"Sauvegarde de « {server.name} » créée ({_size_text(backup.size_bytes)}"
                + (", serveur en marche)" if backup.running else ")"),
                server,
            )
            session.commit()

    def _finish(
        self, request: _Request, phase: BackupPhase, code: str | None, message: str | None
    ) -> None:
        self._update(request.server_id, phase=phase, error_code=code, error_message=message)
        if phase is not BackupPhase.FAILED:
            return
        try:
            with self.database.session() as session:
                server = session.get(Server, request.server_id)
                EventService(session).record(
                    EventLevel.ERROR,
                    "backup.failed",
                    f"Échec de la sauvegarde de « {request.server_name} »",
                    server,
                )
                session.commit()
        except Exception:  # the journal is best effort here
            logger.exception("Could not record the failed backup of %s", request.server_id)


def _check_status(status: ServerStatus) -> bool:
    """True if the server runs (its saves must be paused); refused if neither
    stopped nor up and ready."""
    if status is ServerStatus.STOPPED:
        return False
    if status is ServerStatus.RUNNING:
        return True
    if status is ServerStatus.ORPHANED:
        raise ConflictError(
            "console_unavailable",
            "This server outlived a MineControl crash: stop it, then back it up.",
        )
    if status is ServerStatus.STOPPING:
        raise ConflictError("server_stopping", "This server is stopping.")
    raise ConflictError("server_not_running", "Wait until the server is ready.")


class BackupService:
    """Reads the finished backups of a server."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def list(self, server_id: str) -> list[Backup]:
        """Newest first."""
        query = (
            select(Backup)
            .where(Backup.server_id == server_id)
            .order_by(Backup.created_at.desc(), Backup.id)
        )
        return list(self.session.scalars(query))

    def get(self, server_id: str, backup_id: str) -> Backup:
        backup = self.session.get(Backup, backup_id)
        if backup is None or backup.server_id != server_id:
            raise NotFoundError("backup_not_found", "This backup does not exist.")
        return backup
