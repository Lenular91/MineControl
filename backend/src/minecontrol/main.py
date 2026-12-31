"""FastAPI application factory."""

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import psutil
from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool

from minecontrol import __version__
from minecontrol.api import console_ws, v1
from minecontrol.api.errors import install_error_handlers
from minecontrol.api.frontend import install_frontend
from minecontrol.api.remote_auth import RemoteSessionMiddleware, RemoteSockets
from minecontrol.api.security import LocalOnlyMiddleware, allowed_origins
from minecontrol.core.config import Settings
from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.engine import build_engine
from minecontrol.db.migrate import migrate_database
from minecontrol.db.models import (
    EventLevel,
    PregenState,
    RemoteAccess,
    VitalsLevel,
    WorldPregen,
)
from minecontrol.services.adoptium import AdoptiumCatalog
from minecontrol.services.autostart import AutoStart
from minecontrol.services.backup_schedule import BackupScheduler
from minecontrol.services.backups import BackupManager
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.console import ConsoleHub
from minecontrol.services.crash_restarts import CrashRestarter
from minecontrol.services.daily_restarts import DailyRestarts
from minecontrol.services.datapack_changes import DatapackChanges
from minecontrol.services.discord import DiscordClient
from minecontrol.services.discord_posts import DiscordPosts
from minecontrol.services.events import EventService
from minecontrol.services.fabric import FabricCatalog
from minecontrol.services.fallen_kingdom import FallenKingdom
from minecontrol.services.file_manager import FileManager
from minecontrol.services.fk_console import FkTracker
from minecontrol.services.fk_items import Catalog
from minecontrol.services.forge import ForgeCatalog
from minecontrol.services.friends import FriendsAccess, whitelist_enabled
from minecontrol.services.java_installs import JavaInstaller
from minecontrol.services.java_runtimes import ManagedRuntime, RuntimeStore
from minecontrol.services.java_selection import JavaSelector
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.metrics import MetricsSampler, Target
from minecontrol.services.minigames import installed_arenas, minigames_bundle
from minecontrol.services.minigames_evening import MinigamesEvening
from minecontrol.services.minigames_tracker import MinigamesTracker
from minecontrol.services.minigames_update import MinigamesUpdates
from minecontrol.services.mod_share import ModSharer
from minecontrol.services.neoforge import NeoForgeCatalog
from minecontrol.services.orphans import OrphanManager
from minecontrol.services.paper import PaperCatalog
from minecontrol.services.performance_mods import ADDON_CATALOGS
from minecontrol.services.players import ConsolePlayers, PlayerProbe
from minecontrol.services.plugin_catalog import PluginCatalog
from minecontrol.services.pregen import PregenController
from minecontrol.services.processes import ProcessManager
from minecontrol.services.remote import JsonCache, RemoteJson, build_http_client
from minecontrol.services.server_creation import ServerCreation
from minecontrol.services.server_export import ServerExporter
from minecontrol.services.server_files import ServerJarResolver
from minecontrol.services.server_import import ServerImporter
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.server_management import ServerManagement
from minecontrol.services.servers import ServerService
from minecontrol.services.stat_history import StatHistory
from minecontrol.services.stat_names import StatNames
from minecontrol.services.system_info import SystemInfoService
from minecontrol.services.tps import TpsReadings
from minecontrol.services.vitals import Around, VitalsSampler
from minecontrol.services.vitals_details import VitalsDetails


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown.

    Startup prepares the data directory and upgrades the database schema
    (refusing to start if that fails). Shutdown stops every running Minecraft
    server gracefully (``stop`` command, ADR 0002), then closes the database.
    """
    layout: DataLayout = app.state.layout
    layout.ensure()
    revision = await run_in_threadpool(
        migrate_database, layout.database_file, layout.database_dir / "pre-migration"
    )
    database = Database(build_engine(layout.database_file), expected_revision=revision)
    app.state.database = database
    app.state.remote_host = await run_in_threadpool(_remote_host, database)
    app.state.started_at = time.monotonic()
    app.state.system_info = SystemInfoService(layout.root)
    http_client = build_http_client()
    app.state.remote = RemoteJson(http_client, JsonCache(layout.cache_dir))
    app.state.runtimes = RuntimeStore(layout.runtimes_dir)
    await run_in_threadpool(app.state.runtimes.cleanup)  # interrupted installs

    def java_installed(runtime: ManagedRuntime) -> None:
        with database.session() as session:
            EventService(session).record(
                EventLevel.INFO,
                "java.installed",
                f"Java {runtime.major} installé ({runtime.version})",
            )
            session.commit()

    app.state.java_installer = JavaInstaller(
        app.state.runtimes,
        http_client,
        lambda major: AdoptiumCatalog(app.state.remote).latest_jre(major),
        on_installed=java_installed,
    )
    app.state.server_installer = ServerInstaller(
        database,
        layout,
        http_client,
        lambda: ServerJarResolver(
            MojangCatalog(app.state.remote),
            PaperCatalog(app.state.remote),
            FabricCatalog(app.state.remote),
            NeoForgeCatalog(app.state.remote),
            ForgeCatalog(app.state.remote),
        ),
        system_memory_mb=psutil.virtual_memory().total // 2**20,
        mods=lambda software: PluginCatalog(app.state.remote, ADDON_CATALOGS[software]),
        runtimes=app.state.runtimes,
    )
    await run_in_threadpool(app.state.server_installer.recover)  # interrupted installs
    await run_in_threadpool(FileManager.cleanup, layout)  # uploads cut short
    app.state.backups = BackupManager(database, layout)
    app.state.server_installer.backups = app.state.backups  # modpack updates
    await run_in_threadpool(app.state.backups.cleanup)  # recover interrupted restores first
    # An update of the minigames that a cut stopped half-way is ended now (ADR 0103).
    app.state.minigames_updates = MinigamesUpdates(database, layout, app.state.backups)
    await run_in_threadpool(app.state.minigames_updates.recover_all)
    await run_in_threadpool(ServerManagement.cleanup, layout.servers_dir)  # cut deletions
    app.state.exporter = ServerExporter(database, layout, app.state.backups)
    await run_in_threadpool(app.state.exporter.cleanup)  # exported files of last time
    app.state.sharer = ModSharer(layout, client=http_client)
    await run_in_threadpool(app.state.sharer.cleanup)  # players' mods of last time
    app.state.importer = ServerImporter(
        database,
        layout,
        lambda session: ServerCreation(
            ServerService(session, system_memory_mb=psutil.virtual_memory().total // 2**20),
            MojangCatalog(app.state.remote),
            PaperCatalog(app.state.remote),
            FabricCatalog(app.state.remote),
            JavaSelector(app.state.runtimes, AdoptiumCatalog(app.state.remote)),
            NeoForgeCatalog(app.state.remote),
            ForgeCatalog(app.state.remote),
        ),
        app.state.server_installer,
        system_memory_mb=psutil.virtual_memory().total // 2**20,
    )
    await run_in_threadpool(app.state.importer.cleanup)  # imports cut short
    # Runs left open by a crash: orphans still running, or lost (ADR 0002).
    app.state.orphans = OrphanManager(
        database, layout, system_memory_mb=psutil.virtual_memory().total // 2**20
    )
    await run_in_threadpool(app.state.orphans.scan)
    console_players = ConsolePlayers()  # estimate for versions without MSMP
    memory_mb = psutil.virtual_memory().total // 2**20

    def players_count(server_id: str) -> int | None:
        players = app.state.metrics.players(server_id)
        return None if players is None else len(players.names)

    # Pre-generation of worlds with Chunky while nobody plays (ADR 0039).
    app.state.pregen = PregenController(
        database,
        lambda session: Lifecycle(
            ServerService(session, system_memory_mb=memory_mb),
            app.state.processes,
            app.state.orphans,
            backups=app.state.backups,
        ),
        players_count,
    )
    # The game master's controls of Fallen Kingdom servers (ADR 0042).
    fk_tracker = FkTracker()

    def online_players(server_id: str) -> list[str] | None:
        players = app.state.metrics.players(server_id)
        return None if players is None else list(players.names)

    app.state.fallen_kingdom = FallenKingdom(
        database,
        layout,
        lambda session: Lifecycle(
            ServerService(session, system_memory_mb=memory_mb),
            app.state.processes,
            app.state.orphans,
            backups=app.state.backups,
        ),
        fk_tracker,
        app.state.backups,
        online_players,
        app.state.pregen,
    )
    app.state.fk_items = Catalog()
    # An evening on a minigames server: next game, players, scores (ADR 0054).
    minigames = minigames_bundle()
    minigames_tracker = MinigamesTracker(
        [game.id for game in minigames.games],
        minigames.rooms,
        # a server that was not updated has its own numbers
        installed=lambda server_id: installed_arenas(layout.server_dir(server_id)),
    )
    app.state.minigames_evening = MinigamesEvening(
        database,
        layout,
        lambda session: Lifecycle(
            ServerService(session, system_memory_mb=memory_mb),
            app.state.processes,
            app.state.orphans,
            backups=app.state.backups,
        ),
        minigames_tracker,
        console_players.names,  # at once; the metrics are 5 seconds late
    )
    app.state.console = ConsoleHub(
        listeners=[console_players, app.state.pregen, fk_tracker, minigames_tracker]
    )
    app.state.server_installer.world_prep = app.state.pregen.prepare
    app.state.processes = ProcessManager(
        database,
        layout,
        app.state.runtimes,
        http_client,
        lambda version_id: MojangCatalog(app.state.remote).version(version_id).version,
        system_memory_mb=psutil.virtual_memory().total // 2**20,
        console=app.state.console,
        # what its diagnosis takes is prepared at each start (ADR 0104)
        diagnosed=lambda sid: app.state.vitals.config(sid).level is not VitalsLevel.OFF,
    )
    # Ports opened on the box for friends while servers run (ADR 0032).
    app.state.friends = FriendsAccess(
        database,
        whitelist=lambda sid: whitelist_enabled(layout, sid),
        is_running=lambda server_id: (
            app.state.processes.info(server_id) is not None
            or app.state.orphans.info(server_id) is not None
        ),
    )
    app.state.processes.start_listeners.append(app.state.friends.on_start)
    app.state.processes.ready_listeners.append(app.state.minigames_evening.on_ready)
    app.state.processes.launch_listeners.append(app.state.minigames_updates.recover)
    app.state.processes.launch_listeners.append(app.state.fallen_kingdom.before_start)
    # Datapack changes waiting for a reload (ADR 0034).
    app.state.datapack_changes = DatapackChanges()
    app.state.processes.start_listeners.append(app.state.datapack_changes.clear)
    app.state.processes.exit_listeners.append(app.state.friends.on_exit)
    app.state.friends.cleanup(set(app.state.orphans.all_info()))  # in the background
    app.state.friends.start()
    # Daily snapshots of players' statistics (ADR 0033).
    app.state.stat_history = StatHistory(
        database,
        layout,
        running=lambda: [*app.state.processes.all_info(), *app.state.orphans.all_info()],
    )
    app.state.processes.exit_listeners.append(app.state.stat_history.on_exit)
    app.state.stat_history.start()  # snapshots what was played since the last launch
    # French names of statistics, loaded in the background when first asked.
    app.state.stat_names = StatNames(
        app.state.remote,
        lambda version_id: MojangCatalog(app.state.remote).version(version_id).asset_index,
    )
    player_probe = PlayerProbe(layout, console_players)
    app.state.tps = TpsReadings()
    app.state.metrics = MetricsSampler(lambda: running_processes(app), players=player_probe.players)
    app.state.metrics.start()
    # How the running servers feel, and their slowdowns (ADR 0104).
    app.state.vitals = VitalsSampler(
        database,
        layout,
        lambda: processes_to_ask(app),
        is_ready=lambda server_id: is_ready(app, server_id),
        around=lambda server_id: around(app, server_id),
    )
    app.state.vitals_details = VitalsDetails(app.state.vitals, layout)
    app.state.vitals.start()
    app.state.backup_scheduler = BackupScheduler(
        database,
        app.state.backups,
        lambda session: Lifecycle(
            ServerService(session, system_memory_mb=memory_mb),
            app.state.processes,
            app.state.orphans,
            backups=app.state.backups,
        ),
    )
    app.state.backup_scheduler.start()
    # Restart after a crash (ADR 0023): told of every exit by the process manager.
    app.state.crash_restarts = CrashRestarter(
        database,
        lambda session: Lifecycle(
            ServerService(session, system_memory_mb=memory_mb),
            app.state.processes,
            app.state.orphans,
            backups=app.state.backups,
            restarts=app.state.crash_restarts,
        ),
    )
    app.state.processes.exit_listeners.append(app.state.crash_restarts.on_exit)
    # Daily restarts with a countdown in the chat (ADR 0023).
    app.state.daily_restarts = DailyRestarts(
        database,
        lambda session: Lifecycle(
            ServerService(session, system_memory_mb=memory_mb),
            app.state.processes,
            app.state.orphans,
            backups=app.state.backups,
        ),
    )
    app.state.daily_restarts.start()
    # The servers the user chose start with MineControl, one by one (ADR 0023).
    app.state.autostart = AutoStart(
        database,
        lambda session: Lifecycle(
            ServerService(session, system_memory_mb=memory_mb),
            app.state.processes,
            app.state.orphans,
            backups=app.state.backups,
        ),
    )
    app.state.autostart.start()
    # The server's state and the evening's results on Discord (ADR 0075).
    app.state.discord = DiscordPosts(
        database,
        DiscordClient(http_client),
        lambda session: Lifecycle(
            ServerService(session, system_memory_mb=memory_mb),
            app.state.processes,
            app.state.orphans,
            backups=app.state.backups,
        ),
        console_players.names,
        app.state.minigames_evening.playing,
    )
    app.state.discord.start()
    app.state.pregen.start()
    fk_service = app.state.fallen_kingdom
    fk_service.start_events()
    try:
        yield
    finally:
        await run_in_threadpool(app.state.autostart.shutdown)  # no start while closing
        await run_in_threadpool(fk_service.shutdown_events)
        await run_in_threadpool(app.state.pregen.shutdown)
        app.state.crash_restarts.shutdown()  # before the servers are stopped
        await run_in_threadpool(app.state.daily_restarts.shutdown)
        await run_in_threadpool(app.state.backup_scheduler.shutdown)
        await run_in_threadpool(app.state.importer.shutdown)  # before the installer's
        await run_in_threadpool(app.state.exporter.shutdown)  # cancels files in progress
        await run_in_threadpool(app.state.sharer.shutdown)
        await run_in_threadpool(app.state.backups.shutdown)  # cancels archives in progress
        await run_in_threadpool(app.state.metrics.shutdown)
        await run_in_threadpool(app.state.vitals.shutdown)
        player_probe.close()
        await run_in_threadpool(app.state.friends.shutdown)  # closes the box's ports
        # Servers first: "stop" to each, waiting for them to save (ADR 0002).
        await run_in_threadpool(app.state.processes.shutdown)
        await run_in_threadpool(app.state.discord.shutdown)  # says they are closed
        app.state.stat_history.shutdown()
        await run_in_threadpool(app.state.stat_history.snapshot_all)  # the runs just ended
        app.state.orphans.shutdown()  # left as they are, found again next time
        await run_in_threadpool(app.state.server_installer.shutdown)  # cancels downloads
        await run_in_threadpool(app.state.java_installer.shutdown)
        http_client.close()
        database.dispose()


def _remote_host(database: Database) -> str | None:
    """The Tailscale name accepted as Host, if remote access is enabled (ADR 0031)."""
    with database.session() as session:
        settings = session.get(RemoteAccess, 1)
        return settings.host if settings is not None and settings.enabled else None


def running_processes(app: FastAPI) -> list[Target]:
    """Every server process to measure: started by MineControl, or orphaned."""
    processes = app.state.processes.all_info()
    orphans = app.state.orphans.all_info()
    return [
        Target(server_id, info.pid, info.started_at)
        for server_id, info in [*processes.items(), *orphans.items()]
    ]


def processes_to_ask(app: FastAPI) -> list[Target]:
    """Those that still answer: once told to stop, a server only logs errors when asked."""
    processes, orphans = app.state.processes, app.state.orphans
    return [
        target
        for target in running_processes(app)
        if (info := processes.info(target.server_id) or orphans.info(target.server_id)) is not None
        and info.stop_requested_at is None
    ]


def is_ready(app: FastAPI, server_id: str) -> bool:
    """It takes commands. An orphan did long ago."""
    process = app.state.processes.info(server_id)
    return process is None or process.ready_at is not None


def around(app: FastAPI, server_id: str) -> Around:
    """What was going on when a server slowed down."""
    players = app.state.metrics.players(server_id)
    during = [f"game:{name}" for name in app.state.minigames_evening.playing(server_id)]
    if app.state.backups.busy(server_id):
        during.append("backup")
    with app.state.database.session() as session:
        pregen = session.get(WorldPregen, server_id)
        if pregen is not None and pregen.state is PregenState.RUNNING:
            during.append("pregen")
    return Around(None if players is None else len(players.names), tuple(during))


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build a new, fully configured application instance."""
    settings = settings or Settings()
    app = FastAPI(title="MineControl", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.layout = DataLayout(settings.data_dir)

    # Remote access (ADR 0031): this PC's Tailscale name while enabled, else None.
    app.state.remote_host = None
    app.state.remote_sockets = RemoteSockets()
    # Starlette runs the last added middleware first: Host/Origin, then session.
    app.add_middleware(RemoteSessionMiddleware)
    app.add_middleware(
        LocalOnlyMiddleware,
        allowed_origins=allowed_origins({settings.port, settings.dev_frontend_port}),
        remote_host=lambda: app.state.remote_host,
    )
    install_error_handlers(app)
    app.include_router(v1.router)
    app.include_router(console_ws.router)
    install_frontend(app, settings.frontend_dir)  # catch-all: keep last
    return app
