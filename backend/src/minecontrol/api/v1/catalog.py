"""Minecraft version catalogue: Mojang versions, Paper, Fabric, NeoForge and Forge
availability.

Routes are synchronous (thread pool): they may wait on Mojang, Paper, Fabric,
NeoForge or Forge. Any of them but Mojang failing never hides the Mojang
catalogue: its availability is reported as unknown instead.
"""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query

from minecontrol.api.deps import (
    get_fabric_catalog,
    get_forge_catalog,
    get_java_selector,
    get_mojang_catalog,
    get_neoforge_catalog,
    get_paper_catalog,
    get_remote,
)
from minecontrol.db.models import ServerSoftware
from minecontrol.schemas.catalog import (
    CatalogResponse,
    CatalogVersion,
    CatalogVersionDetail,
    FabricAvailability,
    FabricServerInfo,
    ForgeAvailability,
    ForgeServerInfo,
    JavaRequirement,
    NeoForgeAvailability,
    NeoForgeServerInfo,
    PaperAvailability,
    PaperBuildInfo,
    PaperServer,
    PerformanceAvailability,
    PerformanceModInfo,
    SourceStatus,
    VanillaServer,
    VersionWarning,
)
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.services.catalog import Channel, MojangCatalog, VersionSummary
from minecontrol.services.errors import NotFoundError, UnavailableError
from minecontrol.services.fabric import FabricCatalog, FabricVersions
from minecontrol.services.forge import ForgeCatalog, ForgeVersions
from minecontrol.services.java_selection import JavaSelector, required_major
from minecontrol.services.neoforge import NeoForgeCatalog, NeoForgeVersions
from minecontrol.services.paper import PaperCatalog, PaperVersions
from minecontrol.services.performance_mods import MOD_CATALOGS, availability, performance_loader
from minecontrol.services.plugin_catalog import PluginCatalog
from minecontrol.services.remote import RemoteJson

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/catalog",
    tags=["catalog"],
    responses={503: {"model": ErrorResponse, "description": "Mojang unreachable, nothing cached"}},
)

VersionId = Annotated[
    str,
    Path(pattern=r"^[0-9A-Za-z][0-9A-Za-z .\-_]{0,63}$", description="Minecraft version id"),
]


def _paper_versions(paper: PaperCatalog, *, refresh: bool) -> PaperVersions | None:
    try:
        return paper.versions(refresh=refresh)
    except UnavailableError:
        logger.warning("Paper catalogue unavailable", exc_info=True)
        return None


def _fabric_versions(fabric: FabricCatalog, *, refresh: bool) -> FabricVersions | None:
    try:
        return fabric.versions(refresh=refresh)
    except UnavailableError:
        logger.warning("Fabric catalogue unavailable", exc_info=True)
        return None


def _neoforge_versions(neoforge: NeoForgeCatalog, *, refresh: bool) -> NeoForgeVersions | None:
    try:
        return neoforge.versions(refresh=refresh)
    except UnavailableError:
        logger.warning("NeoForge catalogue unavailable", exc_info=True)
        return None


def _forge_versions(forge: ForgeCatalog, *, refresh: bool) -> ForgeVersions | None:
    try:
        return forge.versions(refresh=refresh)
    except UnavailableError:
        logger.warning("Forge catalogue unavailable", exc_info=True)
        return None


def _status(
    versions: PaperVersions | FabricVersions | NeoForgeVersions | ForgeVersions | None,
) -> SourceStatus:
    if versions is None:
        return SourceStatus(available=False, fetched_at=None, stale=False)
    return SourceStatus(available=True, fetched_at=versions.fetched_at, stale=versions.stale)


def _version(
    summary: VersionSummary,
    paper: PaperVersions | None,
    fabric: FabricVersions | None,
    neoforge: NeoForgeVersions | None,
    forge: ForgeVersions | None,
) -> CatalogVersion:
    return CatalogVersion(
        id=summary.id,
        channel=summary.channel,
        released_at=summary.released_at,
        historical=summary.historical,
        log4shell=summary.log4shell,
        paper=None if paper is None else summary.id in paper.ids,
        fabric=None if fabric is None else summary.id in fabric.ids,
        neoforge=None if neoforge is None else summary.id in neoforge.lines,
        forge=None if forge is None else summary.id in forge.ids,
    )


@router.get("/versions", summary="Minecraft versions that have a server")
def list_versions(
    mojang: Annotated[MojangCatalog, Depends(get_mojang_catalog)],
    paper: Annotated[PaperCatalog, Depends(get_paper_catalog)],
    fabric: Annotated[FabricCatalog, Depends(get_fabric_catalog)],
    neoforge: Annotated[NeoForgeCatalog, Depends(get_neoforge_catalog)],
    forge: Annotated[ForgeCatalog, Depends(get_forge_catalog)],
    channel: Channel | None = None,
    historical: Annotated[bool, Query(description="Include versions older than 1.8")] = True,
    paper_only: Annotated[bool, Query(description="Only versions Paper provides")] = False,
    fabric_only: Annotated[bool, Query(description="Only versions Fabric provides")] = False,
    neoforge_only: Annotated[
        bool, Query(description="Only versions NeoForge covers (stable or beta)")
    ] = False,
    forge_only: Annotated[
        bool, Query(description="Only versions MineControl installs Forge for")
    ] = False,
    search: Annotated[str | None, Query(max_length=64)] = None,
    refresh: Annotated[
        bool, Query(description="Ignore the cache (falls back to it offline)")
    ] = False,
) -> CatalogResponse:
    catalog = mojang.catalog(refresh=refresh)
    paper_versions = _paper_versions(paper, refresh=refresh)
    fabric_versions = _fabric_versions(fabric, refresh=refresh)
    neoforge_versions = _neoforge_versions(neoforge, refresh=refresh)
    forge_versions = _forge_versions(forge, refresh=refresh)
    needle = search.strip().casefold() if search else ""

    versions = [
        _version(summary, paper_versions, fabric_versions, neoforge_versions, forge_versions)
        for summary in catalog.versions
        if (channel is None or summary.channel is channel)
        and (historical or not summary.historical)
        and (not paper_only or (paper_versions is not None and summary.id in paper_versions.ids))
        and (not fabric_only or (fabric_versions is not None and summary.id in fabric_versions.ids))
        and (
            not neoforge_only
            or (neoforge_versions is not None and summary.id in neoforge_versions.lines)
        )
        and (not forge_only or (forge_versions is not None and summary.id in forge_versions.ids))
        and needle in summary.id.casefold()
    ]
    return CatalogResponse(
        versions=versions,
        total=len(catalog.versions),
        latest_release=catalog.latest_release,
        latest_snapshot=catalog.latest_snapshot,
        mojang=SourceStatus(available=True, fetched_at=catalog.fetched_at, stale=catalog.stale),
        paper=_status(paper_versions),
        fabric=_status(fabric_versions),
        neoforge=_status(neoforge_versions),
        forge=_status(forge_versions),
    )


@router.get(
    "/performance",
    summary="Performance mods an optimized server of this software and version would get",
)
def get_performance(
    software: Annotated[ServerSoftware, Query(description="The software chosen in the wizard")],
    minecraft_version: Annotated[
        str, Query(pattern=r"^[0-9A-Za-z][0-9A-Za-z .\-_]{0,63}$", description="Minecraft version")
    ],
    fabric: Annotated[FabricCatalog, Depends(get_fabric_catalog)],
    remote: Annotated[RemoteJson, Depends(get_remote)],
) -> PerformanceAvailability:
    loader = performance_loader(software, minecraft_version, fabric)
    if loader is None:
        return PerformanceAvailability(loader=None, mods=[], reachable=True)
    found, reachable = availability(
        PluginCatalog(remote, MOD_CATALOGS[loader]), loader, minecraft_version
    )
    return PerformanceAvailability(
        loader=loader,
        mods=[
            PerformanceModInfo(project_id=mod.project_id, name=mod.name, available=available)
            for mod, available in found
        ],
        reachable=reachable,
    )


@router.get(
    "/versions/{version_id}",
    summary="One version: Java, Vanilla, Paper, Fabric, NeoForge and Forge servers, warnings",
    responses={404: {"model": ErrorResponse, "description": "version_not_found"}},
)
def get_version(
    version_id: VersionId,
    mojang: Annotated[MojangCatalog, Depends(get_mojang_catalog)],
    paper: Annotated[PaperCatalog, Depends(get_paper_catalog)],
    fabric: Annotated[FabricCatalog, Depends(get_fabric_catalog)],
    neoforge: Annotated[NeoForgeCatalog, Depends(get_neoforge_catalog)],
    forge: Annotated[ForgeCatalog, Depends(get_forge_catalog)],
    java: Annotated[JavaSelector, Depends(get_java_selector)],
) -> CatalogVersionDetail:
    detail = mojang.version(version_id)
    paper_versions = _paper_versions(paper, refresh=False)
    fabric_versions = _fabric_versions(fabric, refresh=False)
    neoforge_versions = _neoforge_versions(neoforge, refresh=False)
    forge_versions = _forge_versions(forge, refresh=False)
    summary = detail.version

    warnings = [
        warning
        for warning, applies in (
            (VersionWarning.LOG4SHELL, summary.log4shell),
            (VersionWarning.HISTORICAL, summary.historical),
            (VersionWarning.SNAPSHOT, summary.channel is Channel.SNAPSHOT),
        )
        if applies
    ]
    server = detail.server
    paper_server = _paper_server(paper, paper_versions, version_id)
    installed = java.store.list()

    def requirement(required: int) -> JavaRequirement:
        choice = java.choose(required, installed)
        return JavaRequirement(
            required=choice.required,
            recommended=choice.recommended,
            runtime_id=choice.runtime.id if choice.runtime else None,
        )

    return CatalogVersionDetail(
        version=_version(
            summary, paper_versions, fabric_versions, neoforge_versions, forge_versions
        ),
        java_major=detail.java_major,
        vanilla=VanillaServer(
            available=server is not None,
            sha1=server.sha1 if server else None,
            size=server.size if server else None,
        ),
        paper=paper_server,
        fabric=_fabric_server(fabric, fabric_versions, version_id),
        neoforge=_neoforge_server(neoforge_versions, version_id),
        forge=_forge_server(forge_versions, version_id),
        java=requirement(detail.java_major),
        paper_java=(
            requirement(required_major(detail.java_major, paper_server.java_minimum))
            if paper_server.availability is PaperAvailability.AVAILABLE
            else None
        ),
        warnings=warnings,
    )


def _fabric_server(
    fabric: FabricCatalog, versions: FabricVersions | None, version_id: str
) -> FabricServerInfo:
    unknown = FabricServerInfo(
        availability=FabricAvailability.UNKNOWN, loader_version=None, libraries=0
    )
    if versions is None:
        return unknown
    if version_id not in versions.ids:
        return unknown.model_copy(update={"availability": FabricAvailability.UNAVAILABLE})
    try:
        server = fabric.server(version_id)
    except NotFoundError:
        return unknown.model_copy(update={"availability": FabricAvailability.UNAVAILABLE})
    except UnavailableError:
        logger.warning("Fabric server profile for %s unavailable", version_id, exc_info=True)
        return unknown
    return FabricServerInfo(
        availability=FabricAvailability.AVAILABLE,
        loader_version=server.loader_version,
        libraries=len(server.libraries),
    )


def _neoforge_server(versions: NeoForgeVersions | None, version_id: str) -> NeoForgeServerInfo:
    if versions is None:
        return NeoForgeServerInfo(
            availability=NeoForgeAvailability.UNKNOWN, version=None, latest_beta=None, builds=0
        )
    line = versions.lines.get(version_id)
    if line is None:
        return NeoForgeServerInfo(
            availability=NeoForgeAvailability.UNAVAILABLE, version=None, latest_beta=None, builds=0
        )
    return NeoForgeServerInfo(
        availability=(
            NeoForgeAvailability.AVAILABLE if line.stable else NeoForgeAvailability.BETA_ONLY
        ),
        version=line.stable,
        latest_beta=line.latest_beta,
        builds=line.builds,
    )


def _forge_server(versions: ForgeVersions | None, version_id: str) -> ForgeServerInfo:
    if versions is None:
        return ForgeServerInfo(availability=ForgeAvailability.UNKNOWN, version=None, latest=None)
    line = versions.lines.get(version_id)
    if line is None:
        return ForgeServerInfo(
            availability=ForgeAvailability.UNAVAILABLE, version=None, latest=None
        )
    if not line.supported:
        availability = ForgeAvailability.NOT_SUPPORTED
    elif line.recommended:
        availability = ForgeAvailability.AVAILABLE
    else:
        availability = ForgeAvailability.LATEST_ONLY
    return ForgeServerInfo(
        availability=availability,
        version=line.recommended if line.supported else None,
        latest=line.latest if line.supported else None,
    )


def _paper_server(
    paper: PaperCatalog, versions: PaperVersions | None, version_id: str
) -> PaperServer:
    unknown = PaperServer(
        availability=PaperAvailability.UNKNOWN,
        support=None,
        java_minimum=None,
        build=None,
        experimental_builds=0,
    )
    if versions is None:
        return unknown
    if version_id not in versions.ids:
        return unknown.model_copy(update={"availability": PaperAvailability.UNAVAILABLE})
    try:
        version = paper.version(version_id)
    except NotFoundError:
        return unknown.model_copy(update={"availability": PaperAvailability.UNAVAILABLE})
    except UnavailableError:
        logger.warning("Paper version %s unavailable", version_id, exc_info=True)
        return unknown

    build = version.stable_build
    return PaperServer(
        availability=(
            PaperAvailability.AVAILABLE
            if build
            else PaperAvailability.EXPERIMENTAL_ONLY
            if version.experimental_builds
            else PaperAvailability.UNAVAILABLE
        ),
        support=version.support,
        java_minimum=version.java_minimum,
        build=(
            PaperBuildInfo(
                number=build.number,
                published_at=build.published_at,
                sha256=build.sha256,
                size=build.size,
            )
            if build
            else None
        ),
        experimental_builds=version.experimental_builds,
    )
