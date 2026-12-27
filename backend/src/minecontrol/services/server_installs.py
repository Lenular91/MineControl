"""Background installation of a server's files, polled by the interface.

An installation downloads the verified jar into ``servers/<id>/``, writes the
keys MineControl manages in ``server.properties`` and, only if the user
accepted it, ``eula.txt``. The server's ``install_state`` in the database
follows it (installing, then installed or failed), so the state survives a
restart; the progress itself lives in memory (single backend worker).

A new Fabric server may also get Fabric API (``services/fabric_api.py``),
and a new optimized server its loader's performance mods
(``services/performance_mods.py``) and smoother ``server.properties``
values, before it is marked installed. Their failure is recorded as a
warning and never fails the server's installation.

A NeoForge server (ADR 0026) is set up by NeoForge's own installer, run with
the managed Java the server will use (``services/neoforge_install.py``): that
Java must be installed first. A Forge server (ADR 0027) likewise, with
Forge's installer (``services/forge_install.py``).

A server made from a modpack (ADR 0025) keeps the pack's exact loader
(Fabric, NeoForge or Forge), also when it is installed again; the pack's
files are put on the server once, by the first installation that succeeds
(``services/modpack_installs.py``).
"""

import logging
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

import httpx2
from sqlalchemy import select
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.models import (
    EventLevel,
    FkCombat,
    FkGame,
    InstalledPlugin,
    InstallState,
    ModpackOrigin,
    PluginSource,
    Server,
    ServerModpack,
    ServerSoftware,
    WorldPregen,
)
from minecontrol.db.types import utc_now
from minecontrol.services.downloads import DownloadCancelledError, rename_with_retry
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    ServiceError,
    UnavailableError,
)
from minecontrol.services.events import EventService
from minecontrol.services.fabric_api import PROJECT_ID, FabricApiInstalled, install_fabric_api
from minecontrol.services.fk_layout import pregen_radius
from minecontrol.services.fk_setup import FK_PROPERTIES, fk_addons
from minecontrol.services.forge_install import install_forge
from minecontrol.services.java_runtimes import InstallPhase, RuntimeStore
from minecontrol.services.loader_install import Popen
from minecontrol.services.minigames import install_minigames, install_plugins
from minecontrol.services.modpack_installs import (
    ModpackUploads,
    PackProgress,
    install_modpack,
    kept_pack,
)
from minecontrol.services.modpack_updates import apply_update, check_same_pack, plan_update
from minecontrol.services.modpacks import read_modpack
from minecontrol.services.neoforge_install import install_neoforge
from minecontrol.services.performance_mods import (
    CHUNKY,
    PerformanceMod,
    PerformanceResult,
    addon_rows,
    install_addons,
    install_performance_mods,
    mods_for,
)
from minecontrol.services.plugin_catalog import PluginCatalog
from minecontrol.services.plugins import MAX_PROJECT_NAME, MAX_VERSION_TEXT, SOFTWARE_NAMES
from minecontrol.services.pregen import DEFAULT_RADIUS, pregen_available
from minecontrol.services.server_files import ServerJarResolver, install_server_jar
from minecontrol.services.server_properties import (
    OPTIMIZED_PROPERTIES,
    add_missing_properties,
    managed_properties,
    update_properties,
    write_eula,
)
from minecontrol.services.servers import ServerService

if TYPE_CHECKING:
    from minecontrol.services.backups import BackupManager

logger = logging.getLogger(__name__)

MAX_PARALLEL_INSTALLS = 2
# Loaders put in place by their own installer, which runs on the server's Java.
INSTALLER_LOADERS = frozenset({ServerSoftware.NEOFORGE, ServerSoftware.FORGE})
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
        mods: Callable[[ServerSoftware], PluginCatalog] | None = None,
        runtimes: RuntimeStore | None = None,
        popen: Popen | None = None,
        max_workers: int = MAX_PARALLEL_INSTALLS,
    ) -> None:
        self.database = database
        self.layout = layout
        self.client = client
        self.resolver = resolver
        self.mods = mods  # Modrinth's mods for a loader: Fabric API, performance mods
        self.runtimes = runtimes  # NeoForge's and Forge's installers run on a managed Java
        self.popen = popen  # tests replace the installer's process
        self.system_memory_mb = system_memory_mb
        self._executor = ThreadPoolExecutor(max_workers, thread_name_prefix="server-install")
        self._lock = threading.Lock()
        self._jobs: dict[str, ServerInstallJob] = {}
        self._cancel: dict[str, threading.Event] = {}
        self._fabric_api: set[str] = set()
        self._performance: set[str] = set()
        self._pregen: set[str] = set()
        self._skip: dict[str, threading.Event] = {}
        # Starts a just-installed server for a short world generation, then stops it
        # (PregenController.prepare); set once built
        self.world_prep: Callable[[str, threading.Event], None] | None = None
        self.backups: BackupManager | None = None  # set once built: modpack updates back up

    # ------------------------------------------------------------------ public

    def start(
        self,
        server_id: str,
        *,
        fabric_api: bool = False,
        performance: bool = False,
        pregen: bool = False,
    ) -> ServerInstallJob:
        """Install (or reinstall) the server's files in the background; with
        ``fabric_api``, a Fabric server also gets Fabric API; with ``performance``,
        a modded server gets its loader's performance mods and optimized settings;
        with ``pregen``, Chunky and, once the EULA is accepted, a short world
        preparation."""
        return self._begin(
            server_id,
            lambda: self._run(server_id),
            fabric_api=fabric_api,
            performance=performance,
            pregen=pregen,
        )

    def start_update(self, server_id: str, upload_id: str) -> ServerInstallJob:
        """Update a stopped server's modpack to a received pack, in the background:
        a backup first, then only the files the pack changed and the user did not."""
        uploads = ModpackUploads(self.layout)
        uploads.existing(upload_id)
        return self._begin(server_id, lambda: self._run_update(server_id, upload_id))

    def _begin(
        self,
        server_id: str,
        worker: Callable[[], None],
        *,
        fabric_api: bool = False,
        performance: bool = False,
        pregen: bool = False,
    ) -> ServerInstallJob:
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
            self._skip[server_id] = threading.Event()
            if pregen:
                self._pregen.add(server_id)
            else:
                self._pregen.discard(server_id)
            if fabric_api:
                self._fabric_api.add(server_id)
            else:
                self._fabric_api.discard(server_id)
            if performance:
                self._performance.add(server_id)
            else:
                self._performance.discard(server_id)
        try:
            with self.database.session() as session:
                self._servers(session).set_install_state(server_id, InstallState.INSTALLING)
        except Exception:
            with self._lock:
                del self._jobs[server_id]
                self._fabric_api.discard(server_id)
                self._performance.discard(server_id)
                self._pregen.discard(server_id)
            raise
        self._executor.submit(worker)
        return job

    def get(self, server_id: str) -> ServerInstallJob:
        with self._lock:
            job = self._jobs.get(server_id)
        if job is None:
            raise NotFoundError("install_not_found", "No installation for this server.")
        return job

    def skip_world(self, server_id: str) -> None:
        """End the world's preparation now: the server stops, the rest of the world
        is generated later, while it is empty."""
        with self._lock:
            job = self._jobs.get(server_id)
            skip = self._skip.get(server_id)
            if job is None or job.finished or skip is None:
                raise NotFoundError("install_not_found", "No installation for this server.")
            skip.set()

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
                self._skip.pop(server_id, None)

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
            for event in (*self._cancel.values(), *self._skip.values()):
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
                java_major = server.java_major
                modpack = session.get(ServerModpack, server_id)
                loader = modpack.loader_version if modpack is not None else None
                apply_pack = modpack is not None and modpack.applied_at is None
                fk_game = session.get(FkGame, server_id)
                fk_combat = fk_game.combat if fk_game is not None else None
                minigames = server.minigames
            jar = self.resolver().resolve(software, version, loader=loader)
            directory = self._directory(server_id)
            if jar.neoforge is not None:
                self._install_neoforge(server_id, jar.neoforge, java_major, progress, cancel)
            elif jar.forge is not None:
                self._install_forge(server_id, version, jar.forge, java_major, progress, cancel)
            else:
                install_server_jar(self.client, jar, directory, progress=progress, cancel=cancel)
            with self._lock:
                wants_fabric_api = server_id in self._fabric_api and modpack is None
                self._fabric_api.discard(server_id)
                optimized = server_id in self._performance and modpack is None
                self._performance.discard(server_id)
                pregen = server_id in self._pregen and modpack is None
                self._pregen.discard(server_id)
            fabric_api: FabricApiInstalled | ServiceError | None = None
            if jar.fabric is not None and wants_fabric_api:
                fabric_api = self._install_fabric_api(directory, version, cancel)
            performance: PerformanceResult | None = None
            if optimized and mods_for(software):
                present = self._present_mods(server_id)
                if isinstance(fabric_api, FabricApiInstalled):
                    present.add(PROJECT_ID)
                performance = self._install_performance(
                    directory, software, version, cancel, present
                )
            chunky: PerformanceResult | ServiceError | None = None
            if pregen and pregen_available(software):
                chunky = self._install_chunky(server_id, directory, software, version, cancel)
            fk_plugins = (
                self._install_fk(server_id, directory, version, fk_combat, cancel)
                if fk_combat is not None
                else None
            )
            games_plugins = self._install_minigames(directory, cancel) if minigames else None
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
                if performance is not None:
                    self._record_performance(session, server, version, performance)
                if chunky is not None:
                    self._record_chunky(session, server, chunky)
                if fk_plugins is not None:
                    session.add_all(addon_rows(server.id, fk_plugins))
                    update_properties(directory, FK_PROPERTIES)
                if games_plugins is not None:
                    session.add_all(addon_rows(server.id, games_plugins))
                if contents is not None:
                    self._record_modpack(session, server, contents)
                update_properties(directory, managed_properties(server))
                if optimized and software is not ServerSoftware.PAPER:
                    add_missing_properties(directory, OPTIMIZED_PROPERTIES)
                if server.eula_accepted_at is not None:
                    write_eula(directory)
                service.set_install_state(
                    server_id,
                    InstallState.INSTALLED,
                    build=jar.build,
                    loader_version=(
                        jar.fabric.loader_version if jar.fabric else jar.neoforge or jar.forge
                    ),
                )
                EventService(session).record(
                    EventLevel.INFO,
                    "server.installed",
                    f"Serveur « {server.name} » installé ({SOFTWARE_NAMES[software]} {version})",
                    server,
                )
                session.commit()
                prepare = self._prepares(session, server, java_major)
            if prepare:
                self._prepare_world(server_id)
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

    def _install_chunky(
        self,
        server_id: str,
        directory: Path,
        software: ServerSoftware,
        version: str,
        cancel: threading.Event,
    ) -> PerformanceResult | ServiceError:
        """Chunky, for the world's pre-generation; a failure is reported, not fatal."""
        if self.mods is None:
            return ServiceError("mods_catalog_unavailable", "No mod catalogue configured.")
        try:
            return install_addons(
                self.mods(software),
                self.client,
                directory,
                software,
                version,
                (CHUNKY,),
                cancel=cancel,
                present=self._present_mods(server_id),
            )
        except DownloadCancelledError:
            raise
        except ServiceError as exc:
            return exc

    def _install_fk(
        self,
        server_id: str,
        directory: Path,
        version: str,
        combat: FkCombat,
        cancel: threading.Event,
    ) -> PerformanceResult:
        """The Fallen Kingdom plugins (ADR 0042): without them the server is not one,
        so a missing or failed plugin fails the installation."""
        if self.mods is None:
            raise UnavailableError("fk_plugin_unavailable", "No plugin catalogue configured.")
        result = install_addons(
            self.mods(ServerSoftware.PAPER),
            self.client,
            directory,
            ServerSoftware.PAPER,
            version,
            fk_addons(combat),
            cancel=cancel,
            present=self._present_mods(server_id),
        )
        if result.missing or result.failed:
            names = ", ".join([*result.missing, *result.failed])
            raise UnavailableError(
                "fk_plugin_unavailable",
                f"{names} could not be installed for Minecraft {version}.",
            )
        return result

    def _install_minigames(
        self, directory: Path, cancel: threading.Event
    ) -> PerformanceResult | None:
        """The lobby and its games (ADR 0053); a failure fails the installation."""
        if self.mods is None:
            raise UnavailableError(
                "minigames_plugin_unavailable", "No plugin catalogue configured."
            )
        return install_minigames(
            self.mods(ServerSoftware.PAPER), self.client, directory, cancel=cancel
        )

    def add_minigames_plugins(
        self, directory: Path, plugins: Sequence[PerformanceMod]
    ) -> PerformanceResult:
        """Those an update brings to a server made before them (ADR 0071)."""
        if self.mods is None:
            raise UnavailableError(
                "minigames_plugin_unavailable", "No plugin catalogue configured."
            )
        return install_plugins(self.mods(ServerSoftware.PAPER), self.client, directory, plugins)

    def _record_chunky(
        self, session: Session, server: Server, result: PerformanceResult | ServiceError
    ) -> None:
        if isinstance(result, PerformanceResult) and not (result.missing or result.failed):
            session.add_all(addon_rows(server.id, result))  # none when already there
            if session.get(WorldPregen, server.id) is None:
                game = session.get(FkGame, server.id)
                radius = pregen_radius(game.border_side) if game is not None else DEFAULT_RADIUS
                session.add(WorldPregen(server_id=server.id, radius_blocks=radius))
            return
        message = (
            f"Chunky n'existe pas encore pour Minecraft {server.minecraft_version}"
            if isinstance(result, PerformanceResult) and CHUNKY.name in result.missing
            else "Chunky n'a pas pu être installé, pas de pré-génération"
        )
        EventService(session).record(
            EventLevel.WARNING, "pregen.chunky_failed", f"« {server.name} » : {message}", server
        )

    def _prepares(self, session: Session, server: Server, java_major: int) -> bool:
        """Whether the world's preparation runs: pre-generation on, EULA accepted,
        the server's Java installed, the preparation wired in."""
        if self.world_prep is None or server.eula_accepted_at is None:
            return False
        if session.get(WorldPregen, server.id) is None:
            return False
        try:
            self._java(java_major)
        except RuleViolationError:
            return False
        return True

    def _prepare_world(self, server_id: str) -> None:
        world_prep = self.world_prep
        if world_prep is None:
            return
        self._update(server_id, phase=InstallPhase.PREPARING_WORLD)
        try:
            world_prep(server_id, self._skip[server_id])
        except Exception:
            logger.exception("World preparation of server %s failed", server_id)
            with self.database.session() as session:
                server = self._servers(session).get(server_id)
                EventService(session).record(
                    EventLevel.WARNING,
                    "pregen.prepare_failed",
                    f"« {server.name} » : la préparation du monde a échoué, "
                    "elle reprendra quand le serveur sera vide",
                    server,
                )
                session.commit()

    def installer_java(self, major: int) -> Path:
        """The Java a loader's installer runs on; raise if it is not installed."""
        return self._java(major)

    def _java(self, major: int) -> Path:
        matching = [
            runtime
            for runtime in (self.runtimes.list() if self.runtimes else [])
            if runtime.major == major
        ]
        if not matching:
            raise RuleViolationError(
                "java_not_installed",
                f"Install Java {major} first: the loader's installer runs on it.",
            )
        return max(matching, key=lambda runtime: runtime.installed_at).java_exe

    def _install_neoforge(
        self,
        server_id: str,
        version: str,
        java_major: int,
        progress: Callable[[int, int], None],
        cancel: threading.Event,
    ) -> None:
        def installing() -> None:
            self._update(server_id, phase=InstallPhase.RUNNING_INSTALLER)

        install_neoforge(
            self.client,
            version,
            self._directory(server_id),
            self._java(java_major),
            self.layout.cache_dir,
            progress=progress,
            installing=installing,
            cancel=cancel,
            popen=self.popen,
        )

    def _install_forge(
        self,
        server_id: str,
        minecraft_version: str,
        build: str,
        java_major: int,
        progress: Callable[[int, int], None],
        cancel: threading.Event,
    ) -> None:
        def installing() -> None:
            self._update(server_id, phase=InstallPhase.RUNNING_INSTALLER)

        install_forge(
            self.client,
            minecraft_version,
            build,
            self._directory(server_id),
            self._java(java_major),
            self.layout.cache_dir,
            progress=progress,
            installing=installing,
            cancel=cancel,
            popen=self.popen,
        )

    def _run_update(self, server_id: str, upload_id: str) -> None:
        cancel = self._cancel[server_id]
        uploads = ModpackUploads(self.layout)
        changing = False  # once true, the folder is no longer as it was

        def progress(done: int, total: int) -> None:
            phase = InstallPhase.VERIFYING if total and done >= total else InstallPhase.DOWNLOADING
            self._update(server_id, phase=phase, downloaded_bytes=done, total_bytes=total)

        def extracting(_done: int, _total: int) -> None:
            self._update(server_id, phase=InstallPhase.EXTRACTING)

        try:
            archive = uploads.existing(upload_id)
            source = uploads.source(upload_id)
            with self.database.session() as session:
                server = self._servers(session).get(server_id)
                modpack = session.get(ServerModpack, server_id)
                if modpack is None or modpack.applied_at is None:
                    raise ConflictError("server_has_no_modpack", "This server has no modpack.")
                check_same_pack(modpack, source)
                software, version = server.software, server.minecraft_version
                java_major = server.java_major
                old = (modpack.loader_version, modpack.version, dict(modpack.contents))
                session.expunge(server)
            pack = read_modpack(archive)
            directory = self._directory(server_id)
            kept = kept_pack(self.layout, server_id)
            plan = plan_update(
                directory,
                old[2],
                old[0],
                old[1],
                kept if kept.is_file() else None,
                pack,
                archive,
                minecraft_version=version,
                software=software,
            )
            new_loader = plan.loader_to != plan.loader_from
            if new_loader and software in INSTALLER_LOADERS:
                self._java(java_major)  # before anything is changed
            if self.backups is not None:
                self._update(server_id, phase=InstallPhase.BACKING_UP)
                label = (
                    f"Avant la mise à jour de {plan.name} ({plan.version_from} → {plan.version_to})"
                )
                self.backups.backup_now(server, label, cancel)

            def before_changes() -> None:
                nonlocal changing
                if not new_loader:
                    changing = True
                    return
                jar = self.resolver().resolve(software, version, loader=plan.loader_to)
                changing = True
                if jar.neoforge is not None:
                    self._install_neoforge(server_id, jar.neoforge, java_major, progress, cancel)
                elif jar.forge is not None:
                    self._install_forge(server_id, version, jar.forge, java_major, progress, cancel)
                else:
                    install_server_jar(self.client, jar, directory, cancel=cancel)

            apply_update(
                self.client,
                plan,
                pack,
                archive,
                directory,
                progress=PackProgress(progress, extracting),
                cancel=cancel,
                before_changes=before_changes,
            )
            rename_with_retry(archive, kept, replace=True)
            uploads.discard(upload_id)  # its note
            with self.database.session() as session:
                service = self._servers(session)
                server = service.get(server_id)
                modpack = session.get(ServerModpack, server_id)
                if modpack is not None:
                    modpack.name = pack.name
                    modpack.version = pack.version
                    modpack.loader_version = pack.loader_version
                    modpack.contents = plan.contents
                    modpack.applied_at = utc_now()
                    modpack.file_name = source.file_name or modpack.file_name
                    if source.origin is ModpackOrigin.MODRINTH:
                        modpack.origin = source.origin
                        modpack.project_id = source.project_id
                        modpack.version_id = source.version_id
                service.set_install_state(
                    server_id, InstallState.INSTALLED, loader_version=pack.loader_version
                )
                kept_text = (
                    f", {len(plan.kept)} fichier(s) modifié(s) par vous gardé(s)"
                    if plan.kept
                    else ""
                )
                EventService(session).record(
                    EventLevel.INFO,
                    "modpack.updated",
                    f"{server.name} : modpack {pack.name} mis à jour "
                    f"({plan.version_from} → {plan.version_to}, "
                    f"{len(plan.changes)} changement(s){kept_text})",
                    server,
                )
                session.commit()
        except DownloadCancelledError:
            self._update_failed(server_id, InstallPhase.CANCELLED, None, None, changing)
        except ServiceError as exc:
            logger.warning("Modpack update of server %s failed: %s", server_id, exc.code)
            self._update_failed(server_id, InstallPhase.FAILED, exc.code, exc.message, changing)
        except Exception:
            logger.exception("Modpack update of server %s failed", server_id)
            self._update_failed(
                server_id,
                InstallPhase.FAILED,
                "update_failed",
                "The update failed unexpectedly.",
                changing,
            )
        else:
            self._update(server_id, phase=InstallPhase.DONE)

    def _update_failed(
        self,
        server_id: str,
        phase: InstallPhase,
        code: str | None,
        message: str | None,
        changing: bool,
    ) -> None:
        """Nothing changed yet: the server stays installed, as it was. Cut while
        changing its files: it is marked failed, its backup restores it."""
        if changing:
            message = f"{message or 'Cancelled.'} Restore the backup made before the update."
        try:
            with self.database.session() as session:
                service = self._servers(session)
                server = service.get(server_id)
                service.set_install_state(
                    server_id, InstallState.FAILED if changing else InstallState.INSTALLED
                )
                if phase is InstallPhase.FAILED or changing:
                    EventService(session).record(
                        EventLevel.ERROR,
                        "modpack.update_failed",
                        f"Échec de la mise à jour du modpack de « {server.name} » ({code})"
                        + (" : restaurez la sauvegarde faite avant" if changing else ""),
                        server,
                    )
                    session.commit()
        except NotFoundError:
            pass
        except Exception:
            logger.exception("Could not record the failed update of %s", server_id)
        self._update(server_id, phase=phase, error_code=code, error_message=message)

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
            return install_fabric_api(
                self.mods(ServerSoftware.FABRIC), self.client, directory, version, cancel=cancel
            )
        except DownloadCancelledError:
            raise
        except ServiceError as exc:
            logger.warning("Fabric API was not installed: %s", exc.code)
            return exc
        except Exception:
            logger.exception("Fabric API was not installed")
            return ServiceError("install_failed", "The installation failed unexpectedly.")

    def _present_mods(self, server_id: str) -> set[str]:
        """The Modrinth projects the server already has from the catalogue."""
        with self.database.session() as session:
            rows = session.scalars(
                select(InstalledPlugin.project_id).where(
                    InstalledPlugin.server_id == server_id,
                )
            )
            return set(rows)

    def _install_performance(
        self,
        directory: Path,
        software: ServerSoftware,
        version: str,
        cancel: threading.Event,
        present: set[str],
    ) -> PerformanceResult:
        """The loader's performance mods; failures are in the result, never raised."""
        names = [mod.name for mod in mods_for(software) if mod.project_id not in present]
        if self.mods is None:
            return PerformanceResult(failed=names)
        try:
            return install_performance_mods(
                self.mods(software),
                self.client,
                directory,
                software,
                version,
                cancel=cancel,
                present=present,
            )
        except DownloadCancelledError:
            raise
        except Exception:
            logger.exception("The performance mods were not installed")
            return PerformanceResult(failed=names)

    @staticmethod
    def _record_performance(
        session: Session, server: Server, minecraft_version: str, result: PerformanceResult
    ) -> None:
        session.add_all(addon_rows(server.id, result))
        events = EventService(session)
        if result.installed or result.missing:
            installed = ", ".join(item.name for item in result.installed) or "aucun"
            message = f"{server.name} : mods de performance installés : {installed}"
            if result.missing:
                message += f" (sans version pour {minecraft_version} : {', '.join(result.missing)})"
            events.record(EventLevel.INFO, "mods.performance_installed", message, server)
        if result.failed:
            events.record(
                EventLevel.WARNING,
                "mods.performance_failed",
                f"{server.name} : mods de performance non installés : "
                f"{', '.join(result.failed)}, installez-les depuis l'onglet Mods",
                server,
            )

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
