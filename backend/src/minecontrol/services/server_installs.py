"""Background installation of a server's files, polled by the interface.

An installation downloads the verified jar into ``servers/<id>/``, writes the
keys MineControl manages in ``server.properties`` and, only if the user
accepted it, ``eula.txt``. The server's ``install_state`` in the database
follows it (installing, then installed or failed), so the state survives a
restart; the progress itself lives in memory (single backend worker).

A new Fabric server may also get Fabric API (``services/fabric_api.py``),
before it is marked installed. Its failure is recorded as a warning and
never fails the server's installation.

A server made from a modpack (ADR 0025) keeps the pack's Fabric loader, also
when it is installed again; the pack's files are put on the server once, by
the first installation that succeeds (``services/modpack_installs.py``).
"""

import logging
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

import httpx2
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.models import (
    EventLevel,
    InstalledPlugin,
    InstallState,
    PluginSource,
    Server,
    ServerModpack,
)
from minecontrol.db.types import utc_now
from minecontrol.services.downloads import DownloadCancelledError
from minecontrol.services.errors import ConflictError, NotFoundError, ServiceError
from minecontrol.services.events import EventService
from minecontrol.services.fabric_api import PROJECT_ID, FabricApiInstalled, install_fabric_api
from minecontrol.services.java_runtimes import InstallPhase
from minecontrol.services.modpack_installs import PackProgress, install_modpack, kept_pack
from minecontrol.services.modpacks import read_modpack
from minecontrol.services.plugin_catalog import PluginCatalog
from minecontrol.services.plugins import MAX_PROJECT_NAME, MAX_VERSION_TEXT
from minecontrol.services.server_files import ServerJarResolver, install_server_jar
from minecontrol.services.server_properties import (
    managed_properties,
    update_properties,
    write_eula,
)
from minecontrol.services.servers import ServerService

logger = logging.getLogger(__name__)

MAX_PARALLEL_INSTALLS = 2
FINISHED = frozenset({InstallPhase.DONE, InstallPhase.FAILED, InstallPhase.CANCELLED})


@dataclass(frozen=True, slots=True)
class ServerInstallJob:
    server_id: str
    phase: InstallPhase
    downloaded_bytes: int
    total_bytes: int
    error_code: str | None
    error_message: str | None
    started_at: datetime

    @property
    def finished(self) -> bool:
        return self.phase in FINISHED


class ServerInstaller:
    def __init__(
        self,
        database: Database,
        layout: DataLayout,
        client: httpx2.Client,
        resolver: Callable[[], ServerJarResolver],
        *,
        system_memory_mb: int,
        mods: Callable[[], PluginCatalog] | None = None,
        max_workers: int = MAX_PARALLEL_INSTALLS,
    ) -> None:
        self.database = database
        self.layout = layout
        self.client = client
        self.resolver = resolver
        self.mods = mods  # Modrinth's mods for Fabric, for Fabric API
        self.system_memory_mb = system_memory_mb
        self._executor = ThreadPoolExecutor(max_workers, thread_name_prefix="server-install")
        self._lock = threading.Lock()
        self._jobs: dict[str, ServerInstallJob] = {}
        self._cancel: dict[str, threading.Event] = {}
        self._fabric_api: set[str] = set()

    # ------------------------------------------------------------------ public

    def start(self, server_id: str, *, fabric_api: bool = False) -> ServerInstallJob:
        """Install (or reinstall) the server's files in the background; with
        ``fabric_api``, a Fabric server also gets Fabric API."""
        with self._lock:
            current = self._jobs.get(server_id)
            if current is not None and not current.finished:
                raise ConflictError("install_running", "This server is already being installed.")
            job = ServerInstallJob(
                server_id=server_id,
                phase=InstallPhase.QUEUED,
                downloaded_bytes=0,
                total_bytes=0,
                error_code=None,
                error_message=None,
                started_at=utc_now(),
            )
            self._jobs[server_id] = job
            self._cancel[server_id] = threading.Event()
            if fabric_api:
                self._fabric_api.add(server_id)
            else:
                self._fabric_api.discard(server_id)
        try:
            with self.database.session() as session:
                self._servers(session).set_install_state(server_id, InstallState.INSTALLING)
        except Exception:
            with self._lock:
                del self._jobs[server_id]
                self._fabric_api.discard(server_id)
            raise
        self._executor.submit(self._run, server_id)
        return job

    def get(self, server_id: str) -> ServerInstallJob:
        with self._lock:
            job = self._jobs.get(server_id)
        if job is None:
            raise NotFoundError("install_not_found", "No installation for this server.")
        return job

    def is_installing(self, server_id: str) -> bool:
        with self._lock:
            job = self._jobs.get(server_id)
        return job is not None and not job.finished

    def forget(self, server_id: str) -> None:
        """The server was deleted: drop its finished installation."""
        with self._lock:
            job = self._jobs.get(server_id)
            if job is not None and job.finished:
                del self._jobs[server_id]
                self._cancel.pop(server_id, None)

    def recover(self) -> None:
        """At startup: installs cut by a stop of MineControl are marked as failed."""
        with self.database.session() as session:
            service = self._servers(session)
            for server in service.list():
                if server.install_state is InstallState.INSTALLING:
                    service.set_install_state(server.id, InstallState.FAILED)
                    EventService(session).record(
                        EventLevel.WARNING,
                        "server.install_interrupted",
                        f"Installation de « {server.name} » interrompue",
                        server,
                    )
                    session.commit()
                directory = self._directory(server.id)
                for leftover in directory.glob(".*.part") if directory.is_dir() else ():
                    leftover.unlink(missing_ok=True)

    def shutdown(self) -> None:
        with self._lock:
            for event in self._cancel.values():
                event.set()
        self._executor.shutdown(wait=True, cancel_futures=True)

    # ------------------------------------------------------------------ worker

    def _servers(self, session: Session) -> ServerService:
        return ServerService(session, system_memory_mb=self.system_memory_mb)

    def _directory(self, server_id: str) -> Path:
        return self.layout.server_dir(server_id)

    def _update(self, server_id: str, **changes: object) -> None:
        with self._lock:
            self._jobs[server_id] = replace(self._jobs[server_id], **changes)  # type: ignore[arg-type]

    def _run(self, server_id: str) -> None:
        cancel = self._cancel[server_id]

        def progress(done: int, total: int) -> None:
            phase = InstallPhase.VERIFYING if total and done >= total else InstallPhase.DOWNLOADING
            self._update(server_id, phase=phase, downloaded_bytes=done, total_bytes=total)

        try:
            if cancel.is_set():
                raise DownloadCancelledError
            with self.database.session() as session:
                server = self._servers(session).get(server_id)
                software, version = server.software, server.minecraft_version
                modpack = session.get(ServerModpack, server_id)
                loader = modpack.loader_version if modpack is not None else None
                apply_pack = modpack is not None and modpack.applied_at is None
            jar = self.resolver().resolve(software, version, loader=loader)
            directory = self._directory(server_id)
            install_server_jar(self.client, jar, directory, progress=progress, cancel=cancel)
            with self._lock:
                wants_fabric_api = server_id in self._fabric_api and modpack is None
                self._fabric_api.discard(server_id)
            fabric_api: FabricApiInstalled | ServiceError | None = None
            if jar.fabric is not None and wants_fabric_api:
                fabric_api = self._install_fabric_api(directory, version, cancel)
            contents = (
                self._install_modpack(server_id, directory, progress, cancel)
                if apply_pack
                else None
            )
            with self.database.session() as session:
                service = self._servers(session)
                server = service.get(server_id)
                if fabric_api is not None:
                    self._record_fabric_api(session, server, fabric_api)
                if contents is not None:
                    self._record_modpack(session, server, contents)
                update_properties(directory, managed_properties(server))
                if server.eula_accepted_at is not None:
                    write_eula(directory)
                service.set_install_state(
                    server_id,
                    InstallState.INSTALLED,
                    build=jar.build,
                    loader_version=jar.fabric.loader_version if jar.fabric else None,
                )
                EventService(session).record(
                    EventLevel.INFO,
                    "server.installed",
                    f"Serveur « {server.name} » installé ({software.value.capitalize()} {version})",
                    server,
                )
                session.commit()
        except DownloadCancelledError:
            self._finish(server_id, InstallPhase.CANCELLED, None, None)
        except ServiceError as exc:
            logger.warning("Installation of server %s failed: %s", server_id, exc.code)
            self._finish(server_id, InstallPhase.FAILED, exc.code, exc.message)
        except Exception:
            logger.exception("Installation of server %s failed", server_id)
            self._finish(
                server_id,
                InstallPhase.FAILED,
                "install_failed",
                "The installation failed unexpectedly.",
            )
        else:
            self._update(server_id, phase=InstallPhase.DONE)

    def _install_modpack(
        self,
        server_id: str,
        directory: Path,
        progress: Callable[[int, int], None],
        cancel: threading.Event,
    ) -> dict[str, object]:
        """The pack's files on the server; the pack is read again, as kept."""
        archive = kept_pack(self.layout, server_id)
        if not archive.is_file():
            raise NotFoundError("modpack_missing", "The modpack of this server is missing.")
        pack = read_modpack(archive)

        def extracting(_done: int, _total: int) -> None:
            self._update(server_id, phase=InstallPhase.EXTRACTING)

        return install_modpack(
            self.client,
            pack,
            archive,
            directory,
            progress=PackProgress(progress, extracting),
            cancel=cancel,
        )

    @staticmethod
    def _record_modpack(session: Session, server: Server, contents: dict[str, object]) -> None:
        modpack = session.get(ServerModpack, server.id)
        if modpack is None:
            return  # the pack was dropped meanwhile
        modpack.contents = contents
        modpack.applied_at = utc_now()
        EventService(session).record(
            EventLevel.INFO,
            "modpack.installed",
            f"{server.name} : modpack {modpack.name} {modpack.version} installé",
            server,
        )

    def _install_fabric_api(
        self, directory: Path, version: str, cancel: threading.Event
    ) -> FabricApiInstalled | ServiceError:
        """Fabric API in ``mods/``, or why not; cancelling still cancels the whole job."""
        if self.mods is None:
            return ServiceError("mods_catalog_unavailable", "No mod catalogue configured.")
        try:
            return install_fabric_api(self.mods(), self.client, directory, version, cancel=cancel)
        except DownloadCancelledError:
            raise
        except ServiceError as exc:
            logger.warning("Fabric API was not installed: %s", exc.code)
            return exc
        except Exception:
            logger.exception("Fabric API was not installed")
            return ServiceError("install_failed", "The installation failed unexpectedly.")

    @staticmethod
    def _record_fabric_api(
        session: Session, server: Server, result: FabricApiInstalled | ServiceError
    ) -> None:
        events = EventService(session)
        if isinstance(result, ServiceError):
            events.record(
                EventLevel.WARNING,
                "mods.fabric_api_failed",
                f"{server.name} : Fabric API n'a pas pu être installée ({result.code}), "
                "installez-la depuis l'onglet Mods",
                server,
            )
            return
        file = result.file
        session.add(
            InstalledPlugin(
                server_id=server.id,
                source=PluginSource.MODRINTH,
                project_id=PROJECT_ID,
                project_name=result.name[:MAX_PROJECT_NAME],
                version_id=result.version.version_id[:MAX_VERSION_TEXT],
                version_name=result.version.name[:MAX_VERSION_TEXT],
                file_name=result.file_name,
                size_bytes=file.size,
                algorithm=file.algorithm,
                digest=file.digest,
            )
        )
        events.record(
            EventLevel.INFO,
            "mods.installed",
            f"{server.name} : mod {result.name} {result.version.name} installé depuis Modrinth",
            server,
        )

    def _finish(
        self, server_id: str, phase: InstallPhase, code: str | None, message: str | None
    ) -> None:
        """Failed or cancelled: the job says why, the database says FAILED."""
        try:
            with self.database.session() as session:
                service = self._servers(session)
                server = service.get(server_id)
                service.set_install_state(server_id, InstallState.FAILED)
                if phase is InstallPhase.FAILED:
                    EventService(session).record(
                        EventLevel.ERROR,
                        "server.install_failed",
                        f"Échec de l'installation de « {server.name} » ({code})",
                        server,
                    )
                    session.commit()
        except NotFoundError:
            pass  # the server was deleted meanwhile
        except Exception:
            logger.exception("Could not record the failed installation of %s", server_id)
        self._update(server_id, phase=phase, error_code=code, error_message=message)
