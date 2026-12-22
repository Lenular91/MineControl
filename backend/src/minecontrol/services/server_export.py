"""Exporting a server to a file, to import it on another PC (ADR 0035).

The export first makes a fresh manual backup, "Export du JJ/MM/AAAA", through
:class:`BackupManager` (so a running server is copied the same safe way),
then gathers every backup of the server, its statistics history, its
settings and what it installed from a catalogue into one
``.minecontrol.zip`` in ``cache/exports``. The progress lives in memory, one
export per server; the file is removed 24 hours after it was made, and at
the next start of MineControl.
"""

import base64
import logging
import shutil
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from enum import Enum, StrEnum
from pathlib import Path
from typing import Any

from sqlalchemy import inspect, select

from minecontrol import __version__
from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.models import (
    Backup,
    BackupKind,
    BackupSchedule,
    EventLevel,
    FkGame,
    InstalledDatapack,
    InstalledPlugin,
    PlayerStatSnapshot,
    Server,
    ServerModpack,
)
from minecontrol.db.types import utc_now
from minecontrol.services.backup_archive import (
    PARTIAL_SUFFIX,
    BackupCancelledError,
    check_free_space,
)
from minecontrol.services.backup_live import ConsoleSaver
from minecontrol.services.backups import BackupManager, BackupPhase
from minecontrol.services.errors import ConflictError, ServiceError
from minecontrol.services.events import EventService
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.map_export import write_map
from minecontrol.services.modpack_installs import kept_pack
from minecontrol.services.server_package import (
    PACKAGE_FORMAT,
    SUFFIX,
    PackageBackup,
    PackageGame,
    PackageManifest,
    PackageSettings,
    package_name,
    write_package,
)

logger = logging.getLogger(__name__)

KEPT_FOR = timedelta(hours=24)
_POLL_SECONDS = 0.2


class ExportPhase(StrEnum):
    BACKING_UP = "backing_up"  # the fresh backup
    PACKING = "packing"
    DONE = "done"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ExportJob:
    server_id: str
    phase: ExportPhase
    done_bytes: int
    total_bytes: int
    file_name: str | None  # offered to the browser once done
    error_code: str | None
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None = None
    world_only: bool = False

    @property
    def finished(self) -> bool:
        return self.phase in {ExportPhase.DONE, ExportPhase.FAILED}


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Enum):
        return value.value
    return value


def catalog_row(row: object) -> dict[str, Any]:
    """A catalogue row as JSON, without its own id and its server's."""
    return {
        column.key: _plain(getattr(row, column.key))
        for column in inspect(row).mapper.column_attrs
        if column.key not in {"id", "server_id"}
    }


class ServerExporter:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        backups: BackupManager,
        *,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.database = database
        self.layout = layout
        self.backups = backups
        self.clock = clock
        self._executor = ThreadPoolExecutor(1, thread_name_prefix="export")
        self._lock = threading.RLock()
        self._jobs: dict[str, ExportJob] = {}
        self._stop = threading.Event()

    # ------------------------------------------------------------------ public

    def start(
        self,
        server: Server,
        *,
        status: Callable[[], ServerStatus],
        saver: ConsoleSaver,
        world_only: bool = False,
    ) -> ExportJob:
        """Back the server up (stopped, or up and ready), then pack it."""
        self.cleanup()
        with self._lock:
            current = self._jobs.get(server.id)
            if current is not None and not current.finished:
                raise ConflictError("export_running", "This server is already being exported.")
            label = f"Export du {self.clock().astimezone():%d/%m/%Y}"
            snapshot = self.backups.start(
                server, BackupKind.MANUAL, label, status=status, saver=saver
            )
            self._remove_file(server.id)
            job = ExportJob(
                server_id=server.id,
                phase=ExportPhase.BACKING_UP,
                world_only=world_only,
                done_bytes=0,
                total_bytes=0,
                file_name=None,
                error_code=None,
                error_message=None,
                started_at=self.clock(),
            )
            self._jobs[server.id] = job
        self._executor.submit(self._run, server.id, snapshot.job_id)
        return job

    def job(self, server_id: str) -> ExportJob | None:
        with self._lock:
            return self._jobs.get(server_id)

    def file(self, server_id: str, *, world_only: bool = False) -> Path:
        """The finished file; ``export_not_ready`` otherwise."""
        self.cleanup()
        job = self.job(server_id)
        path = self._path(server_id, world_only)
        if (
            job is None
            or job.world_only != world_only
            or job.phase is not ExportPhase.DONE
            or not path.is_file()
        ):
            raise ConflictError("export_not_ready", "Export this server first.")
        return path

    def cleanup(self) -> None:
        """Files older than 24 hours go, and any file no export knows (at startup: all)."""
        directory = self.layout.exports_dir
        with self._lock:
            now = self.clock()
            for server_id, job in list(self._jobs.items()):
                if job.finished_at is not None and now - job.finished_at > KEPT_FOR:
                    del self._jobs[server_id]
            known = {
                self._path(sid, job.world_only).name + suffix
                for sid, job in self._jobs.items()
                for suffix in ("", PARTIAL_SUFFIX)
            }
            if directory.is_dir():
                for child in directory.iterdir():
                    if child.name not in known:
                        _remove(child)

    def shutdown(self) -> None:
        self._stop.set()
        self._executor.shutdown(wait=True, cancel_futures=True)

    # ------------------------------------------------------------------ worker

    def _path(self, server_id: str, world_only: bool = False) -> Path:
        suffix = ".map.zip" if world_only else SUFFIX
        return self.layout.exports_dir / f"{server_id}{suffix}"

    def _remove_file(self, server_id: str) -> None:
        _remove(self._path(server_id))
        _remove(self._path(server_id, True))

    def _update(self, server_id: str, **changes: object) -> None:
        with self._lock:
            self._jobs[server_id] = replace(self._jobs[server_id], **changes)  # type: ignore[arg-type]

    def _run(self, server_id: str, job_id: str) -> None:
        try:
            backup_id = self._wait_for_backup(server_id, job_id)
            self._update(server_id, phase=ExportPhase.PACKING)
            job = self.job(server_id)
            if job and job.world_only:
                file_name = self._map(server_id, backup_id)
            else:
                file_name = self._pack(server_id, backup_id)
            self._update(
                server_id,
                phase=ExportPhase.DONE,
                file_name=file_name,
                finished_at=self.clock(),
            )
        except BackupCancelledError:
            self._fail(server_id, "export_cancelled", "MineControl was closed during the export.")
        except ServiceError as exc:
            logger.warning("Export of server %s failed: %s", server_id, exc.code)
            self._fail(server_id, exc.code, exc.message)
        except Exception:
            logger.exception("Export of server %s failed", server_id)
            self._fail(server_id, "export_failed", "The export failed.")

    def _fail(self, server_id: str, code: str, message: str) -> None:
        self._remove_file(server_id)
        self._update(
            server_id,
            phase=ExportPhase.FAILED,
            error_code=code,
            error_message=message,
            finished_at=self.clock(),
        )

    def _wait_for_backup(self, server_id: str, job_id: str) -> str:
        while True:
            job = self.backups.job(server_id)
            if job is None or job.job_id != job_id:
                raise ConflictError("export_failed", "The backup of this server was lost.")
            if job.finished:
                break
            if self._stop.is_set():
                raise BackupCancelledError
            self._update(server_id, done_bytes=job.done_bytes, total_bytes=job.total_bytes)
            time.sleep(_POLL_SECONDS)
        if job.phase is not BackupPhase.DONE or job.backup_id is None:
            raise ConflictError(
                job.error_code or "backup_failed",
                job.error_message or "The backup of this server failed.",
            )
        return job.backup_id

    def _map(self, server_id: str, backup_id: str) -> str:
        with self.database.session() as session:
            backup = session.get(Backup, backup_id)
            if backup is None or backup.server_id != server_id:
                raise ConflictError("backup_file_missing", "The map backup is missing.")
            archive, digest = self.backups.archive(backup), backup.sha256
        write_map(
            archive,
            digest,
            self._path(server_id, True),
            self._stop,
            lambda done, total: self._update(server_id, done_bytes=done, total_bytes=total),
        )
        return f"Carte-{self.clock().astimezone():%Y-%m-%d}.zip"

    def _pack(self, server_id: str, backup_id: str) -> str:
        """Write the file; returns the name offered to the browser."""
        with self.database.session() as session:
            server = session.get(Server, server_id)
            if server is None:
                raise ConflictError("server_not_found", "This server no longer exists.")
            backups = [  # an archive deleted by hand is left out
                backup
                for backup in session.scalars(
                    select(Backup).where(Backup.server_id == server_id).order_by(Backup.created_at)
                )
                if backup.id == backup_id or self.backups.archive(backup).is_file()
            ]
            if not any(item.id == backup_id for item in backups):
                raise ConflictError("backup_file_missing", "The export backup is missing.")
            schedule = session.get(BackupSchedule, server_id)
            settings = PackageSettings(
                name=server.name,
                software=server.software,
                minecraft_version=server.minecraft_version,
                software_build=server.software_build,
                loader_version=server.loader_version,
                java_major=server.java_major,
                memory_min_mb=server.memory_min_mb,
                memory_max_mb=server.memory_max_mb,
                port=server.port,
                max_players=server.max_players,
                gamemode=server.gamemode,
                difficulty=server.difficulty,
                motd=server.motd,
                jvm_profile=server.jvm_profile,
                restart_on_crash=server.restart_on_crash,
                daily_restart_minute=server.daily_restart_minute,
                backup_interval_hours=schedule.interval_hours if schedule else None,
                backup_keep=schedule.keep if schedule else None,
                vanilla_optimized=server.vanilla_optimized,
                minigames=server.minigames,
            )
            game = session.get(FkGame, server_id)
            fk = PackageGame.model_validate(game) if game else None
            if fk is not None:
                fk.check(settings, {backup.id for backup in backups})
            manifest = PackageManifest(
                fallen_kingdom=fk,
                format=PACKAGE_FORMAT,
                app_version=__version__,
                exported_at=self.clock(),
                settings=settings,
                backups=[
                    PackageBackup(
                        id=backup.id,
                        created_at=backup.created_at,
                        kind=backup.kind,
                        label=backup.label,
                        minecraft_version=backup.minecraft_version,
                        size_bytes=backup.size_bytes,
                        file_count=backup.file_count,
                        sha256=backup.sha256,
                        running=backup.running,
                    )
                    for backup in backups
                ],
                current_backup=backup_id,
            )
            archives = {backup.id: self.backups.archive(backup) for backup in backups}
            stats = [
                {
                    "uuid": snapshot.uuid,
                    "taken_at": snapshot.taken_at.isoformat(),
                    "data": base64.b64encode(snapshot.data).decode("ascii"),
                }
                for snapshot in session.scalars(
                    select(PlayerStatSnapshot)
                    .where(PlayerStatSnapshot.server_id == server_id)
                    .order_by(PlayerStatSnapshot.taken_at, PlayerStatSnapshot.uuid)
                )
            ]
            plugins = session.scalars(
                select(InstalledPlugin).where(InstalledPlugin.server_id == server_id)
            )
            datapacks = session.scalars(
                select(InstalledDatapack).where(InstalledDatapack.server_id == server_id)
            )
            modpack = session.get(ServerModpack, server_id)
            catalog = {
                "plugins": [catalog_row(row) for row in plugins],
                "datapacks": [catalog_row(row) for row in datapacks],
                "modpack": catalog_row(modpack) if modpack else None,
            }
            file_name = package_name(server.name, self.clock().astimezone().date())
        pack = kept_pack(self.layout, server_id) if modpack else None
        total = sum(path.stat().st_size for path in archives.values())
        if pack is not None and pack.is_file():
            total += pack.stat().st_size
        else:
            pack = None
        directory = self.layout.exports_dir
        directory.mkdir(parents=True, exist_ok=True)
        check_free_space(directory, total)
        self._update(server_id, done_bytes=0, total_bytes=total)

        def progress(done: int) -> None:
            if self._stop.is_set():
                raise BackupCancelledError
            self._update(server_id, done_bytes=done)

        write_package(
            self._path(server_id),
            manifest,
            archives,
            stats,
            catalog,
            modpack=pack,
            progress=progress,
        )
        with self.database.session() as session:
            EventService(session).record(
                EventLevel.INFO,
                "server.exported",
                f"« {settings.name} » exporté dans un fichier",
                session.get(Server, server_id),
            )
            session.commit()
        return file_name


def _remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)
