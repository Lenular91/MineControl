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
import uuid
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
from minecontrol.db.models import (
    MAX_BACKUP_LABEL_LENGTH,
    Backup,
    BackupKind,
    EventLevel,
    FkGame,
    InstallState,
    Server,
)
from minecontrol.db.types import utc_now
from minecontrol.services.backup_archive import (
    PARTIAL_SUFFIX,
    BackupCancelledError,
    check_free_space,
    source_files,
    write_archive,
)
from minecontrol.services.backup_live import ConsoleSaver, save_all, wait_written
from minecontrol.services.backup_restore import STAGING_PREFIX, check_archive, extract, swap
from minecontrol.services.backup_restore import cleanup as restore_cleanup
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
)
from minecontrol.services.events import EventService
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.server_properties import (
    EULA_FILE,
    managed_properties,
    update_properties,
    write_eula,
)

logger = logging.getLogger(__name__)

MAX_PARALLEL_BACKUPS = 1  # disk bound: one at a time is as fast overall


class BackupOperation(StrEnum):
    BACKUP = "backup"
    RESTORE = "restore"


class BackupPhase(StrEnum):
    QUEUED = "queued"
    SAVING = "saving"  # the running server writes its worlds to disk first
    ARCHIVING = "archiving"  # also the safety backup made before a restore
    RESTORING = "restoring"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


FINISHED = frozenset({BackupPhase.DONE, BackupPhase.FAILED, BackupPhase.CANCELLED})


@dataclass(frozen=True, slots=True)
class BackupJob:
    server_id: str
    operation: BackupOperation
    kind: BackupKind  # of the backup made (the safety one, for a restore)
    phase: BackupPhase
    done_bytes: int
    total_bytes: int
    backup_id: str | None  # the backup made once done; for a restore, the one restored
    safety_backup_id: str | None  # restore: the folder as it was before
    error_code: str | None
    error_message: str | None
    started_at: datetime
    job_id: str  # stable across progress updates, unique even for the same server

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
    keep: int | None = None  # automatic: how many automatic backups to keep


@dataclass(frozen=True, slots=True)
class _Restore:
    backup: _Request  # the safety backup of the folder as it is
    backup_id: str
    created_at: datetime
    archive: Path
    sha256: str
    properties: dict[str, str]  # the keys MineControl manages, rewritten after
    eula_accepted: bool


def _size_text(size: int) -> str:
    return f"{size / 2**20:.0f} Mo" if size >= 2**20 else f"{max(size // 1024, 1)} Ko"


# These values come only from the local database, never from an imported ZIP.
_FK_FIELDS = (
    "expected_players",
    "border_side",
    "game_master",
    "teams",
    "rules",
    "rules_pending",
    "prepared_teams",
    "sent_setup",
    "sent_roster",
    "target_teams",
    "arenas",
    "layout_world",
    "map_plans",
    "originals",
)


class BackupManager:
    def __init__(
        self, database: Database, layout: DataLayout, *, max_workers: int = MAX_PARALLEL_BACKUPS
    ) -> None:
        self.database = database
        self.layout = layout
        self._executor = ThreadPoolExecutor(max_workers, thread_name_prefix="backup")
        self._lock = threading.RLock()
        self._jobs: dict[str, BackupJob] = {}
        self._world_changes: set[str] = set()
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
        keep: int | None = None,
    ) -> BackupJob:
        """Back up a server, stopped or up and ready (its saves are then paused).

        ``keep``: once done, only the newest ``keep`` automatic backups stay.
        """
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
            job = self._new_job(server.id, BackupOperation.BACKUP, kind)
        request = _Request(
            server.id,
            server.name,
            server.software.value,
            server.minecraft_version,
            kind,
            label,
            saver if running else None,
            pid,
            keep,
        )
        self._executor.submit(self._run, request)
        return job

    def restore(
        self,
        server: Server,
        backup: Backup,
        *,
        confirm_name: str,
        status: Callable[[], ServerStatus],
    ) -> BackupJob:
        """Replace a stopped server's folder by a backup, confirmed by the server's
        name; the folder as it was is backed up first."""
        if confirm_name.strip().casefold() != server.name.casefold():
            raise RuleViolationError(
                "confirmation_mismatch", "Type the server name to confirm the restore."
            )
        if backup.minecraft_version != server.minecraft_version:
            raise ConflictError(
                "backup_version_mismatch",
                f"This backup is of Minecraft {backup.minecraft_version}, "
                f"the server runs {server.minecraft_version}.",
            )
        with self._lock:
            self._ensure_idle(server.id)
            if server.install_state is not InstallState.INSTALLED:
                raise ConflictError(
                    "server_not_installed", "This server's files are not installed."
                )
            if status() is not ServerStatus.STOPPED:
                raise ConflictError("server_running", "Stop the server first.")
            job = self._new_job(
                server.id, BackupOperation.RESTORE, BackupKind.PRE_RESTORE, backup_id=backup.id
            )
        safety = _Request(
            server.id,
            server.name,
            server.software.value,
            server.minecraft_version,
            BackupKind.PRE_RESTORE,
            None,
            None,
            None,
        )
        request = _Restore(
            safety,
            backup.id,
            backup.created_at,
            self.archive(backup),
            backup.sha256,
            managed_properties(server),
            server.eula_accepted_at is not None,
        )
        self._executor.submit(self._run_restore, request)
        return job

    def backup_now(self, server: Server, label: str, cancel: threading.Event) -> Backup:
        """Back up a stopped server in the caller's thread (before a modpack update).

        A manual backup: never deleted automatically. The caller makes sure the
        server stays stopped (it is being installed).
        """
        with self._lock:
            self._ensure_idle(server.id)
            self._new_job(server.id, BackupOperation.BACKUP, BackupKind.MANUAL)
        request = _Request(
            server.id,
            server.name,
            server.software.value,
            server.minecraft_version,
            BackupKind.MANUAL,
            label[:MAX_BACKUP_LABEL_LENGTH],
            None,
            None,
        )
        try:
            if cancel.is_set():
                raise BackupCancelledError
            backup = self._archive(request, cancel)
        except BackupCancelledError:
            self._finish(request, BackupPhase.CANCELLED, None, None)
            raise
        except ServiceError as exc:
            self._finish(request, BackupPhase.FAILED, exc.code, exc.message)
            raise
        except Exception:
            self._finish(request, BackupPhase.FAILED, "backup_failed", "The backup failed.")
            raise
        self._update(server.id, phase=BackupPhase.DONE, backup_id=backup.id)
        return backup

    def job(self, server_id: str) -> BackupJob | None:
        with self._lock:
            return self._jobs.get(server_id)

    def changing_world(self, server_id: str) -> bool:
        with self._lock:
            return server_id in self._world_changes

    def busy(self, server_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(server_id)
            return server_id in self._world_changes or (job is not None and not job.finished)

    @contextmanager
    def world_change(self, server_id: str) -> Iterator[None]:
        """Reserve one server for a long copy without holding the global lock during I/O."""
        with self._lock:
            self._ensure_idle(server_id)
            self._world_changes.add(server_id)
        try:
            yield
        finally:
            with self._lock:
                self._world_changes.remove(server_id)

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
        """At startup: archives and extractions cut short by a stop of MineControl
        are removed."""
        restore_cleanup(self.layout.servers_dir)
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

    def _new_job(
        self,
        server_id: str,
        operation: BackupOperation,
        kind: BackupKind,
        *,
        backup_id: str | None = None,
    ) -> BackupJob:
        """Called with the lock held."""
        job = BackupJob(
            server_id=server_id,
            operation=operation,
            kind=kind,
            phase=BackupPhase.QUEUED,
            done_bytes=0,
            total_bytes=0,
            backup_id=backup_id,
            safety_backup_id=None,
            error_code=None,
            error_message=None,
            started_at=utc_now(),
            job_id=uuid.uuid4().hex,
        )
        self._jobs[server_id] = job
        self._cancel[server_id] = threading.Event()
        return job

    def _ensure_idle(self, server_id: str) -> None:
        if server_id in self._world_changes:
            raise ConflictError("world_busy", "Wait for the world operation to finish.")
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
                backup = self._archive(request, cancel)
            else:
                self._update(server_id, phase=BackupPhase.SAVING)
                try:
                    command = save_all(request.software, request.minecraft_version)
                    request.saver.pause(server_id, cancel, command)
                    if command == "save-all":
                        wait_written(self.layout.server_dir(server_id), cancel)
                    backup = self._archive(request, cancel)
                finally:
                    request.saver.resume(server_id)
            # DONE releases the reservation and stops fast polling in the UI.
            # Publish it only after the retention transaction has completed.
            if request.keep is not None:
                self._prune(server_id, request.keep)
            self._update(server_id, phase=BackupPhase.DONE, backup_id=backup.id)
        except BackupCancelledError:
            self._finish(request, BackupPhase.CANCELLED, None, None)
        except ServiceError as exc:
            logger.warning("Backup of server %s failed: %s", server_id, exc.code)
            self._finish(request, BackupPhase.FAILED, exc.code, exc.message)
        except Exception:
            logger.exception("Backup of server %s failed", server_id)
            self._finish(request, BackupPhase.FAILED, "backup_failed", "The backup failed.")

    def _run_restore(self, request: _Restore) -> None:
        server_id = request.backup.server_id
        cancel = self._cancel[server_id]
        server_dir = self.layout.server_dir(server_id)
        staging = server_dir.parent / f"{STAGING_PREFIX}{uuid.uuid4().hex}"
        try:
            entries = check_archive(request.archive, request.sha256)
            safety = self._archive(request.backup, cancel)
            self._update(server_id, safety_backup_id=safety.id)
            total = sum(entry.file_size for entry in entries)
            self._update(server_id, phase=BackupPhase.RESTORING, done_bytes=0, total_bytes=total)
            extract(
                request.archive,
                entries,
                staging,
                cancel=cancel,
                progress=lambda done: self._update(server_id, done_bytes=done),
            )
            update_properties(staging, request.properties, remove={"management-server-secret"})
            if request.eula_accepted:
                write_eula(staging)
            else:  # never accepted through a restore
                (staging / EULA_FILE).unlink(missing_ok=True)
            # Restore the host slot and FK setup along with this exact local archive.
            # Flush before swapping, roll back the transaction on any filesystem error.
            with self.database.session() as session:
                selected = session.get(Backup, request.backup_id)
                game = session.get(FkGame, server_id)
                if selected and selected.server_id == server_id and selected.fk_snapshot and game:
                    for key in _FK_FIELDS:
                        setattr(game, key, selected.fk_snapshot[key])
                    game.rewound = selected.id == game.pregame_backup_id
                    game.server.max_players = game.expected_players + int(bool(game.game_master))
                    update_properties(staging, {"max-players": str(game.server.max_players)})
                    session.flush()
                swap(server_dir, staging)
                session.commit()
            self._record(
                server_id,
                EventLevel.WARNING,
                "backup.restored",
                f"« {request.backup.server_name} » restauré depuis la sauvegarde du "
                f"{request.created_at.astimezone():%d/%m/%Y %H:%M}",
            )
            self._update(server_id, phase=BackupPhase.DONE)
        except BackupCancelledError:
            self._finish(request.backup, BackupPhase.CANCELLED, None, None)
        except ServiceError as exc:
            logger.warning("Restore of server %s failed: %s", server_id, exc.code)
            self._finish(request.backup, BackupPhase.FAILED, exc.code, exc.message)
        except Exception:
            logger.exception("Restore of server %s failed", server_id)
            self._finish(
                request.backup, BackupPhase.FAILED, "restore_failed", "The restore failed."
            )
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def _prune(self, server_id: str, keep: int) -> None:
        """Only the newest ``keep`` automatic backups stay; the others never go."""
        with self.database.session() as session:
            automatic = [
                backup
                for backup in BackupService(session).list(server_id)
                if backup.kind is BackupKind.AUTOMATIC
            ]
            removed = 0
            for backup in automatic[keep:]:
                try:
                    self.archive(backup).unlink(missing_ok=True)
                except OSError:
                    logger.warning("Could not delete the old backup %s", backup.id)
                    continue  # in use: tried again after the next backup
                session.delete(backup)
                removed += 1
            if removed:
                server = session.get(Server, server_id)
                plural = "s" if removed > 1 else ""
                EventService(session).record(
                    EventLevel.INFO,
                    "backup.pruned",
                    f"{removed} ancienne{plural} sauvegarde{plural} automatique{plural} "
                    f"de « {server.name if server else server_id} » supprimée{plural}",
                    server,
                )
            session.commit()

    def _record(self, server_id: str, level: EventLevel, kind: str, message: str) -> None:
        with self.database.session() as session:
            EventService(session).record(level, kind, message, session.get(Server, server_id))
            session.commit()

    def _archive(self, request: _Request, cancel: threading.Event) -> Backup:
        server_id = request.server_id
        files = source_files(self.layout.server_dir(server_id))
        if not any(file.name.casefold() == "server.properties" for file in files):
            raise ConflictError("backup_source_unreadable", "Missing server.properties.")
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
        return backup

    def _save(self, request: _Request, backup: Backup) -> None:
        with self.database.session() as session:
            server = session.get(Server, request.server_id)
            if server is None:  # deleted meanwhile (cannot happen: deletion waits)
                self.archive(backup).unlink(missing_ok=True)
                raise ConflictError("server_not_found", "This server no longer exists.")
            game = session.get(FkGame, server.id)
            if game:
                backup.fk_snapshot = {key: getattr(game, key) for key in _FK_FIELDS}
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
        job = self.job(request.server_id)
        restore = job is not None and job.operation is BackupOperation.RESTORE
        try:
            self._record(
                request.server_id,
                EventLevel.ERROR,
                "backup.restore_failed" if restore else "backup.failed",
                f"Échec de la restauration de « {request.server_name} »"
                if restore
                else f"Échec de la sauvegarde de « {request.server_name} »",
            )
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
