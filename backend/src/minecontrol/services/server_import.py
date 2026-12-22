"""Importing a server exported by MineControl, as a new server (ADR 0035).

Everything is checked before anything is created: the file (``read_package``),
the free space, the catalogue and statistics rows, and every backup's sha256,
each copied out to ``cache/imports/<job>``. Then the server is created from
its settings (adjusted when its name or port is taken here, or its memory is
more than this PC has), installed like a new server, its backups moved in
with new ids, and the fresh backup restored in its folder. The Minecraft
EULA is never carried over: ``eula.txt`` is removed and the server must be
accepted again. If any step fails, the server and all its files go.
"""

import base64
import binascii
import logging
import shutil
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

from sqlalchemy import Enum as SqlEnum
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout, resolve_within, validate_component
from minecontrol.db.database import Database
from minecontrol.db.models import (
    MAX_SERVER_PORT,
    Backup,
    EventLevel,
    FkGame,
    InstalledDatapack,
    InstalledPlugin,
    PlayerStatSnapshot,
    Server,
    ServerModpack,
)
from minecontrol.db.types import UTCDateTime, utc_now
from minecontrol.services.backup_archive import BackupCancelledError, check_free_space
from minecontrol.services.backup_restore import STAGING_PREFIX, check_archive, extract, swap
from minecontrol.services.backup_schedule import DEFAULT_KEEP, ScheduleService
from minecontrol.services.downloads import rename_with_retry
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
)
from minecontrol.services.events import EventService
from minecontrol.services.java_runtimes import InstallPhase
from minecontrol.services.modpack_installs import kept_pack
from minecontrol.services.server_creation import ServerCreation
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.server_package import (
    OpenedPackage,
    PackageSettings,
    extract_backup,
    read_package,
)
from minecontrol.services.server_properties import EULA_FILE, managed_properties, update_properties
from minecontrol.services.servers import NewServer, Reliability, ServerService

logger = logging.getLogger(__name__)

IMPORTS_DIR = "imports"  # in the cache folder: backups checked, waiting for their server
MAX_PORT_SHIFT = 100
MAX_NAME_LENGTH = 64
_POLL_SECONDS = 0.2


class ImportPhase(StrEnum):
    CHECKING = "checking"
    INSTALLING = "installing"
    RESTORING = "restoring"
    DONE = "done"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Adjustment:
    field: Literal["name", "port", "memory"]
    before: str
    after: str


@dataclass(frozen=True, slots=True)
class ImportJob:
    job_id: str
    phase: ImportPhase
    server_id: str | None
    adjustments: list[Adjustment]
    done_bytes: int
    total_bytes: int
    error_code: str | None
    error_message: str | None
    started_at: datetime

    @property
    def finished(self) -> bool:
        return self.phase in {ImportPhase.DONE, ImportPhase.FAILED}


@dataclass(slots=True)
class _Rows:
    """What goes in the database once the server exists, checked beforehand."""

    snapshots: list[dict[str, Any]] = field(default_factory=list)
    plugins: list[dict[str, Any]] = field(default_factory=list)
    datapacks: list[dict[str, Any]] = field(default_factory=list)
    modpack: dict[str, Any] | None = None


def _invalid(detail: str) -> RuleViolationError:
    return RuleViolationError(
        "export_file_invalid", f"This file is not a server exported by MineControl: {detail}"
    )


def _columns(model: type[Any], data: object) -> dict[str, Any]:
    """A catalogue row of the file, typed for ``model``; unknown keys are refused."""
    if not isinstance(data, dict):
        raise _invalid("catalog.json is not valid.")
    columns = {column.key: column for column in inspect(model).columns}
    values: dict[str, Any] = {}
    for key, value in data.items():
        column = columns.get(key)
        if column is None or key in {"id", "server_id"}:
            raise _invalid(f"unknown field {key!r} in catalog.json.")
        try:
            if value is not None and isinstance(column.type, UTCDateTime):
                value = datetime.fromisoformat(value)
            elif value is not None and isinstance(column.type, SqlEnum):
                value = column.type.enum_class(value)  # type: ignore[misc]
            elif key == "file_name":  # later joined to the server's folders
                validate_component(value)
        except (TypeError, ValueError) as exc:
            raise _invalid(f"field {key!r} of catalog.json is not valid.") from exc
        values[key] = value
    return values


def _rows(opened: OpenedPackage) -> _Rows:
    rows = _Rows()
    for item in opened.stats:
        try:
            rows.snapshots.append(
                {
                    "uuid": str(uuid.UUID(item["uuid"])),
                    "taken_at": datetime.fromisoformat(item["taken_at"]),
                    "data": base64.b64decode(item["data"], validate=True),
                }
            )
        except (KeyError, TypeError, ValueError, binascii.Error) as exc:
            raise _invalid("stats.json is not valid.") from exc
    catalog = opened.catalog
    plugins, datapacks = catalog.get("plugins", []), catalog.get("datapacks", [])
    if not isinstance(plugins, list) or not isinstance(datapacks, list):
        raise _invalid("catalog.json is not valid.")
    rows.plugins = [_columns(InstalledPlugin, item) for item in plugins]
    rows.datapacks = [_columns(InstalledDatapack, item) for item in datapacks]
    if catalog.get("modpack") is not None:
        rows.modpack = _columns(ServerModpack, catalog["modpack"])
    return rows


class ServerImporter:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        creation: Callable[[Session], ServerCreation],
        installer: ServerInstaller,
        *,
        system_memory_mb: int,
    ) -> None:
        self.database = database
        self.layout = layout
        self.creation = creation
        self.installer = installer
        self.system_memory_mb = system_memory_mb
        self._executor = ThreadPoolExecutor(1, thread_name_prefix="import")
        self._lock = threading.Lock()
        self._jobs: dict[str, ImportJob] = {}
        self._stop = threading.Event()

    # ------------------------------------------------------------------ public

    @property
    def staging_root(self) -> Path:
        return self.layout.cache_dir / IMPORTS_DIR

    def start(self, package: Path) -> ImportJob:
        """Import ``package`` in the background; the file is removed once done."""
        job = ImportJob(
            job_id=uuid.uuid4().hex,
            phase=ImportPhase.CHECKING,
            server_id=None,
            adjustments=[],
            done_bytes=0,
            total_bytes=0,
            error_code=None,
            error_message=None,
            started_at=utc_now(),
        )
        with self._lock:
            self._jobs[job.job_id] = job
        self._executor.submit(self._run, job.job_id, package)
        return job

    def job(self, job_id: str) -> ImportJob:
        with self._lock:
            job = self._jobs.get(job_id)
        if job is None:
            raise NotFoundError("import_not_found", "No import with this id.")
        return job

    def cleanup(self) -> None:
        """At startup: backups of imports cut short by a stop of MineControl go."""
        shutil.rmtree(self.staging_root, ignore_errors=True)

    def shutdown(self) -> None:
        self._stop.set()
        self._executor.shutdown(wait=True, cancel_futures=True)

    # ------------------------------------------------------------------ worker

    def _update(self, job_id: str, **changes: object) -> None:
        with self._lock:
            self._jobs[job_id] = replace(self._jobs[job_id], **changes)  # type: ignore[arg-type]

    def _run(self, job_id: str, package: Path) -> None:
        staging = resolve_within(self.staging_root, job_id)
        try:
            self._import(job_id, package, staging)
        except BackupCancelledError:
            self._fail(job_id, "import_cancelled", "MineControl was closed during the import.")
        except ServiceError as exc:
            logger.warning("Import %s failed: %s", job_id, exc.code)
            self._fail(job_id, exc.code, exc.message)
        except Exception:
            logger.exception("Import %s failed", job_id)
            self._fail(job_id, "import_failed", "The import failed.")
        finally:
            shutil.rmtree(staging, ignore_errors=True)
            package.unlink(missing_ok=True)

    def _fail(self, job_id: str, code: str, message: str) -> None:
        server_id = self.job(job_id).server_id
        if server_id is not None:
            self._remove_server(server_id)
        self._update(
            job_id, phase=ImportPhase.FAILED, server_id=None, error_code=code, error_message=message
        )

    def _import(self, job_id: str, package: Path, staging: Path) -> None:
        # 1. Everything is checked before the server is created.
        opened = read_package(package)
        manifest = opened.manifest
        rows = _rows(opened)
        total = sum(backup.size_bytes for backup in manifest.backups)
        self._update(job_id, total_bytes=total)
        self.staging_root.mkdir(parents=True, exist_ok=True)
        check_free_space(self.staging_root, total)
        staging.mkdir()
        done = 0
        for backup in manifest.backups:
            self._check_stop()
            extract_backup(
                package,
                opened.backups[backup.id],
                staging / f"{backup.id}.zip",
                backup.sha256,
                cancel=self._stop,
            )
            done += backup.size_bytes
            self._update(job_id, done_bytes=done)
        pack = None
        if opened.modpack is not None and rows.modpack is not None:
            pack = staging / "modpack.mrpack"
            extract_backup(package, opened.modpack, pack, None, cancel=self._stop)

        # 2. The server, adjusted to this PC.
        settings = manifest.settings
        with self.database.session() as session:
            name, port, memory_min, memory_max, adjustments = self._adjust(session, settings)
            server = self.creation(session).create(
                NewServer(
                    name=name,
                    software=settings.software,
                    minecraft_version=settings.minecraft_version,
                    java_major=0,  # chosen from the catalogue
                    memory_min_mb=memory_min,
                    memory_max_mb=memory_max,
                    port=port,
                    max_players=settings.max_players,
                    gamemode=settings.gamemode,
                    difficulty=settings.difficulty,
                    motd=settings.motd,
                    jvm_profile=settings.jvm_profile,
                    accept_eula=False,
                    vanilla_optimized=settings.vanilla_optimized,
                ),
                loader=settings.loader_version,
            )
            server_id = server.id
            self._update(job_id, server_id=server_id, adjustments=adjustments)
            ServerService(session, system_memory_mb=self.system_memory_mb).set_reliability(
                server_id,
                Reliability(
                    restart_on_crash=settings.restart_on_crash,
                    daily_restart_minute=settings.daily_restart_minute,
                    start_with_app=False,  # not started as soon as it arrives
                ),
            )
            if settings.backup_interval_hours is not None:
                ScheduleService(session).set(
                    server_id, settings.backup_interval_hours, settings.backup_keep or DEFAULT_KEEP
                )
            session.commit()

        # 3. Its program, installed like a new server's.
        self._update(job_id, phase=ImportPhase.INSTALLING)
        self.installer.start(server_id)
        while not (install := self.installer.get(server_id)).finished:
            self._check_stop()
            time.sleep(_POLL_SECONDS)
        if install.phase is not InstallPhase.DONE:
            raise ConflictError(
                install.error_code or "install_failed",
                install.error_message or "The server could not be installed.",
            )

        # 4. Its backups and its world.
        self._update(job_id, phase=ImportPhase.RESTORING)
        backups_dir = resolve_within(self.layout.backups_dir, server_id)
        backups_dir.mkdir(parents=True, exist_ok=True)
        current: tuple[Path, str] | None = None
        backup_ids: dict[str, str] = {}
        with self.database.session() as session:
            for info in manifest.backups:
                row = Backup(
                    server_id=server_id,
                    created_at=info.created_at,
                    kind=info.kind,
                    label=info.label,
                    minecraft_version=info.minecraft_version,
                    size_bytes=info.size_bytes,
                    file_count=info.file_count,
                    sha256=info.sha256,
                    running=info.running,
                )
                target = backups_dir / f"{row.id}.zip"
                rename_with_retry(staging / f"{info.id}.zip", target)
                session.add(row)
                backup_ids[info.id] = row.id
                if info.id == manifest.current_backup:
                    current = (target, info.sha256)
            session.commit()
        if current is None:  # read_package checked it
            raise _invalid("the server's current state is missing.")
        self._restore(server_id, *current)

        # 5. Its history and what it installed from a catalogue.
        with self.database.session() as session:
            if game := manifest.fallen_kingdom:
                pregame = game.pregame_backup_id
                session.add(
                    FkGame(
                        server_id=server_id,
                        combat=game.combat,
                        expected_players=game.expected_players,
                        border_side=game.border_side,
                        arenas=game.arenas,
                        layout_world=game.layout_world,
                        game_master=game.game_master,
                        teams=[dict(team) for team in game.model_dump(mode="json")["teams"]],
                        rules=game.rules,
                        rules_pending=game.rules_pending,
                        prepared_teams=game.prepared_teams,
                        pregame_backup_id=backup_ids[pregame] if pregame else None,
                    )
                )
            for snapshot in rows.snapshots:
                session.add(PlayerStatSnapshot(server_id=server_id, **snapshot))
            for plugin in rows.plugins:
                session.add(InstalledPlugin(server_id=server_id, **plugin))
            for datapack in rows.datapacks:
                session.add(InstalledDatapack(server_id=server_id, **datapack))
            if rows.modpack is not None:
                session.add(ServerModpack(server_id=server_id, **rows.modpack))
            imported = session.get(Server, server_id)
            if imported is not None:  # not before: its plugins come from the file
                imported.minigames = manifest.settings.minigames
            EventService(session).record(
                EventLevel.INFO,
                "server.imported",
                f"Serveur « {name} » importé depuis un fichier",
                imported,
            )
            session.commit()
        if pack is not None:
            target = kept_pack(self.layout, server_id)
            target.parent.mkdir(parents=True, exist_ok=True)
            rename_with_retry(pack, target)
        self._update(job_id, phase=ImportPhase.DONE)

    def _restore(self, server_id: str, archive: Path, sha256: str) -> None:
        """The fresh backup in place of the newly installed folder, its jar kept."""
        server_dir = self.layout.server_dir(server_id)
        staging = server_dir.parent / f"{STAGING_PREFIX}{uuid.uuid4().hex}"
        try:
            entries = check_archive(archive, sha256)
            extract(archive, entries, staging, cancel=self._stop, progress=lambda done: None)
            with self.database.session() as session:
                server = session.get(Server, server_id)
                if server is None:
                    raise ConflictError("server_not_found", "This server no longer exists.")
                update_properties(
                    staging, managed_properties(server), remove={"management-server-secret"}
                )
            (staging / EULA_FILE).unlink(missing_ok=True)
            swap(server_dir, staging)
        finally:
            shutil.rmtree(staging, ignore_errors=True)

    def _adjust(
        self, session: Session, settings: PackageSettings
    ) -> tuple[str, int, int, int, list[Adjustment]]:
        adjustments: list[Adjustment] = []
        name = settings.name.strip()
        taken_names = {taken.casefold() for taken in session.scalars(select(Server.name))}
        if name.casefold() in taken_names:
            number = 2
            while True:
                suffix = f" ({number})"
                candidate = name[: MAX_NAME_LENGTH - len(suffix)].rstrip() + suffix
                if candidate.casefold() not in taken_names:
                    break
                number += 1
            adjustments.append(Adjustment("name", name, candidate))
            name = candidate
        ports = set(session.scalars(select(Server.port)))
        port = settings.port
        if port in ports:
            free = next(
                (
                    candidate
                    for candidate in range(
                        port + 1, min(port + MAX_PORT_SHIFT, MAX_SERVER_PORT) + 1
                    )
                    if candidate not in ports
                ),
                None,
            )
            if free is None:
                raise ConflictError("port_taken", "No free port near this server's port.")
            adjustments.append(Adjustment("port", str(port), str(free)))
            port = free
        memory_min, memory_max = settings.memory_min_mb, settings.memory_max_mb
        if memory_max > self.system_memory_mb:
            adjustments.append(Adjustment("memory", str(memory_max), str(self.system_memory_mb)))
            memory_max = self.system_memory_mb
            memory_min = min(memory_min, memory_max)
        return name, port, memory_min, memory_max, adjustments

    def _check_stop(self) -> None:
        if self._stop.is_set():
            raise BackupCancelledError

    def _remove_server(self, server_id: str) -> None:
        """A failed import leaves nothing: the server, its folder, backups and pack."""
        try:
            with self.database.session() as session:
                server = session.get(Server, server_id)
                if server is not None:
                    session.delete(server)
                    session.commit()
        except Exception:
            logger.exception("Could not remove the server of a failed import %s", server_id)
        shutil.rmtree(self.layout.server_dir(server_id), ignore_errors=True)
        shutil.rmtree(resolve_within(self.layout.backups_dir, server_id), ignore_errors=True)
        kept_pack(self.layout, server_id).unlink(missing_ok=True)
