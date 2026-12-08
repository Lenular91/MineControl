"""FastAPI dependencies giving routes typed access to application services."""

from collections.abc import Iterator
from typing import Annotated

import psutil
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.services.adoptium import AdoptiumCatalog
from minecontrol.services.backups import BackupManager
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.console import ConsoleHub
from minecontrol.services.crash_restarts import CrashRestarter
from minecontrol.services.daily_restarts import DailyRestarts
from minecontrol.services.events import EventService
from minecontrol.services.fabric import FabricCatalog
from minecontrol.services.forge import ForgeCatalog
from minecontrol.services.java_installs import JavaInstaller
from minecontrol.services.java_runtimes import RuntimeStore
from minecontrol.services.java_selection import JavaSelector
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.metrics import MetricsSampler
from minecontrol.services.neoforge import NeoForgeCatalog
from minecontrol.services.orphans import OrphanManager
from minecontrol.services.paper import PaperCatalog
from minecontrol.services.processes import ProcessManager
from minecontrol.services.remote import RemoteJson
from minecontrol.services.server_files import ServerJarResolver
from minecontrol.services.server_installs import ServerInstaller
from minecontrol.services.server_management import ServerManagement
from minecontrol.services.servers import ServerService
from minecontrol.services.system_info import SystemInfoService
from minecontrol.services.tps import TpsReadings


def get_system_info(request: Request) -> SystemInfoService:
    service: SystemInfoService = request.app.state.system_info
    return service


def get_started_at(request: Request) -> float:
    started_at: float = request.app.state.started_at
    return started_at


def get_database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


def get_session(database: Annotated[Database, Depends(get_database)]) -> Iterator[Session]:
    """One session per request; services decide when to commit."""
    with database.session() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def get_server_service(session: SessionDep) -> ServerService:
    return ServerService(session, system_memory_mb=psutil.virtual_memory().total // 2**20)


def get_event_service(session: SessionDep) -> EventService:
    return EventService(session)


def get_remote(request: Request) -> RemoteJson:
    remote: RemoteJson = request.app.state.remote
    return remote


def get_mojang_catalog(remote: Annotated[RemoteJson, Depends(get_remote)]) -> MojangCatalog:
    return MojangCatalog(remote)


def get_paper_catalog(remote: Annotated[RemoteJson, Depends(get_remote)]) -> PaperCatalog:
    return PaperCatalog(remote)


def get_fabric_catalog(remote: Annotated[RemoteJson, Depends(get_remote)]) -> FabricCatalog:
    return FabricCatalog(remote)


def get_neoforge_catalog(remote: Annotated[RemoteJson, Depends(get_remote)]) -> NeoForgeCatalog:
    return NeoForgeCatalog(remote)


def get_forge_catalog(remote: Annotated[RemoteJson, Depends(get_remote)]) -> ForgeCatalog:
    return ForgeCatalog(remote)


def get_jar_resolver(
    mojang: Annotated[MojangCatalog, Depends(get_mojang_catalog)],
    paper: Annotated[PaperCatalog, Depends(get_paper_catalog)],
    fabric: Annotated[FabricCatalog, Depends(get_fabric_catalog)],
    neoforge: Annotated[NeoForgeCatalog, Depends(get_neoforge_catalog)],
    forge: Annotated[ForgeCatalog, Depends(get_forge_catalog)],
) -> ServerJarResolver:
    return ServerJarResolver(mojang, paper, fabric, neoforge, forge)


def get_runtime_store(request: Request) -> RuntimeStore:
    store: RuntimeStore = request.app.state.runtimes
    return store


def get_adoptium(remote: Annotated[RemoteJson, Depends(get_remote)]) -> AdoptiumCatalog:
    return AdoptiumCatalog(remote)


def get_java_selector(
    store: Annotated[RuntimeStore, Depends(get_runtime_store)],
    adoptium: Annotated[AdoptiumCatalog, Depends(get_adoptium)],
) -> JavaSelector:
    return JavaSelector(store, adoptium)


def get_java_installer(request: Request) -> JavaInstaller:
    installer: JavaInstaller = request.app.state.java_installer
    return installer


def get_server_installer(request: Request) -> ServerInstaller:
    installer: ServerInstaller = request.app.state.server_installer
    return installer


def get_console(request: Request) -> ConsoleHub:
    console: ConsoleHub = request.app.state.console
    return console


def get_metrics(request: Request) -> MetricsSampler:
    metrics: MetricsSampler = request.app.state.metrics
    return metrics


def get_tps_readings(request: Request) -> TpsReadings:
    readings: TpsReadings = request.app.state.tps
    return readings


def get_backups(request: Request) -> BackupManager:
    backups: BackupManager = request.app.state.backups
    return backups


def get_crash_restarts(request: Request) -> CrashRestarter:
    restarts: CrashRestarter = request.app.state.crash_restarts
    return restarts


def get_daily_restarts(request: Request) -> DailyRestarts:
    daily: DailyRestarts = request.app.state.daily_restarts
    return daily


def get_layout(request: Request) -> DataLayout:
    layout: DataLayout = request.app.state.layout
    return layout


def get_server_management(
    service: Annotated[ServerService, Depends(get_server_service)],
    layout: Annotated[DataLayout, Depends(get_layout)],
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
    console: Annotated[ConsoleHub, Depends(get_console)],
    metrics: Annotated[MetricsSampler, Depends(get_metrics)],
    backups: Annotated[BackupManager, Depends(get_backups)],
) -> ServerManagement:
    return ServerManagement(service, layout, installer, console, metrics, backups)


def get_lifecycle(
    request: Request, service: Annotated[ServerService, Depends(get_server_service)]
) -> Lifecycle:
    processes: ProcessManager = request.app.state.processes
    orphans: OrphanManager = request.app.state.orphans
    return Lifecycle(
        service,
        processes,
        orphans,
        get_metrics(request),
        get_backups(request),
        get_crash_restarts(request),
        get_daily_restarts(request),
    )
