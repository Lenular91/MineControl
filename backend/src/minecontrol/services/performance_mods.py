"""Performance mods, installed with a new optimized server (ADR 0038).

A server created « optimisé » gets, from its own installation job, the mods
of a fixed table that exist for its loader and Minecraft version: they make
the server faster or lighter without changing the game, and every one of
them is optional in the players' game, so nobody has to install anything.

Each mod follows Fabric API's rules (``services/fabric_api.py``): the newest
version for the loader and the game version (a release, then a beta, then an
alpha), downloaded from Modrinth's CDN, checked against its SHA-512, read by
the loader's own reader before it goes to ``mods/``. A required dependency the
server does not have yet is installed the same way. A mod without a version
is skipped, a failure is noted: neither ever fails the server's installation.
"""

import logging
import threading
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import httpx2

from minecontrol.db.models import InstalledPlugin, PluginSource, ServerSoftware
from minecontrol.services.downloads import (
    DownloadCancelledError,
    ExpectedFile,
    download_verified,
    rename_with_retry,
)
from minecontrol.services.errors import ConflictError, ServiceError, UnavailableError
from minecontrol.services.fabric import FabricCatalog
from minecontrol.services.fabric_api import MAX_BYTES, choose, jar_name
from minecontrol.services.file_browser import is_link
from minecontrol.services.forge_mods import FORGE_MODS
from minecontrol.services.mods import FABRIC_MODS
from minecontrol.services.neoforge_mods import NEOFORGE_MODS
from minecontrol.services.plugin_catalog import (
    DOWNLOAD_HOSTS,
    FABRIC_CATALOG,
    FORGE_CATALOG,
    NEOFORGE_CATALOG,
    PAPER_CATALOG,
    CatalogFile,
    CatalogTarget,
    CatalogVersion,
    PluginCatalog,
)
from minecontrol.services.plugins import (
    DISABLED_SUFFIX,
    MAX_PROJECT_NAME,
    MAX_VERSION_TEXT,
    PAPER_PLUGINS,
    AddonKind,
)

logger = logging.getLogger(__name__)

PART = ".performance-mod.jar.part"  # at the top of the server folder: cleaned by recover()

_FABRIC, _NEOFORGE, _FORGE = ServerSoftware.FABRIC, ServerSoftware.NEOFORGE, ServerSoftware.FORGE


@dataclass(frozen=True, slots=True)
class PerformanceMod:
    project_id: str  # Modrinth id, or Hangar slug
    name: str
    loaders: frozenset[ServerSoftware]
    source: PluginSource = PluginSource.MODRINTH
    version_id: str | None = None  # only this version, tested with the others


PERFORMANCE_MODS: tuple[PerformanceMod, ...] = (
    PerformanceMod("gvQqBUqZ", "Lithium", frozenset({_FABRIC, _NEOFORGE})),
    PerformanceMod("uXXizFIs", "FerriteCore", frozenset({_FABRIC, _NEOFORGE, _FORGE})),
    PerformanceMod("fQEb0iXm", "Krypton", frozenset({_FABRIC})),
    PerformanceMod("nmDcB62a", "ModernFix", frozenset({_FABRIC, _NEOFORGE, _FORGE})),
)
# Pre-generates the world (ADR 0039): a mod, or a plugin on Paper.
CHUNKY = PerformanceMod(
    "fALzjamp", "Chunky", frozenset({ServerSoftware.PAPER, _FABRIC, _NEOFORGE, _FORGE})
)

# Modrinth's mods for each loader (and Paper's plugins), and where their jars
# go: the folder, and the reader a jar must pass.
MOD_CATALOGS: dict[ServerSoftware, CatalogTarget] = {
    _FABRIC: FABRIC_CATALOG,
    _NEOFORGE: NEOFORGE_CATALOG,
    _FORGE: FORGE_CATALOG,
}
ADDON_CATALOGS: dict[ServerSoftware, CatalogTarget] = {
    **MOD_CATALOGS,
    ServerSoftware.PAPER: PAPER_CATALOG,
}
_KINDS: dict[ServerSoftware, AddonKind] = {
    _FABRIC: FABRIC_MODS,
    _NEOFORGE: NEOFORGE_MODS,
    _FORGE: FORGE_MODS,
    ServerSoftware.PAPER: PAPER_PLUGINS,
}


def mods_for(software: ServerSoftware) -> tuple[PerformanceMod, ...]:
    return tuple(mod for mod in PERFORMANCE_MODS if software in mod.loaders)


def fabric_covers(fabric: FabricCatalog, minecraft_version: str) -> bool:
    """Fabric publishes a server for this version; False if Fabric is unreachable."""
    try:
        return minecraft_version in fabric.versions().ids
    except UnavailableError:
        logger.warning("Fabric catalogue unavailable", exc_info=True)
        return False


def performance_loader(
    software: ServerSoftware, minecraft_version: str, fabric: FabricCatalog
) -> ServerSoftware | None:
    """The loader whose mods an optimized server of this software gets: Vanilla
    runs on Fabric when Fabric covers the version; None: nothing to install."""
    if software is ServerSoftware.VANILLA:
        return _FABRIC if fabric_covers(fabric, minecraft_version) else None
    return software if mods_for(software) else None


def availability(
    catalog: PluginCatalog, software: ServerSoftware, minecraft_version: str
) -> tuple[list[tuple[PerformanceMod, bool]], bool]:
    """Each mod of the loader and whether it has a version for this game
    version; False as second value: Modrinth could not be asked."""
    found: list[tuple[PerformanceMod, bool]] = []
    reachable = True
    for mod in mods_for(software):
        available = False
        if reachable:
            try:
                versions = catalog.versions(
                    PluginSource.MODRINTH, mod.project_id, minecraft_version
                )
                available = choose(versions) is not None
            except UnavailableError:
                reachable = False
            except ServiceError as exc:
                logger.warning("No versions for %s: %s", mod.name, exc.code)
        found.append((mod, available))
    return found, reachable


@dataclass(frozen=True, slots=True)
class PerformanceInstall:
    project_id: str
    name: str  # the table's, or the dependency's as Modrinth names it
    version: CatalogVersion
    file: CatalogFile
    file_name: str
    source: PluginSource = PluginSource.MODRINTH


@dataclass(frozen=True, slots=True)
class PerformanceResult:
    installed: list[PerformanceInstall] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)  # no version for this game version
    failed: list[str] = field(default_factory=list)  # download, check or catalogue failed


def addon_rows(server_id: str, result: PerformanceResult) -> list[InstalledPlugin]:
    """What was installed, remembered like a mod from the catalogue."""
    return [
        InstalledPlugin(
            server_id=server_id,
            source=item.source,
            project_id=item.project_id,
            project_name=item.name[:MAX_PROJECT_NAME],
            version_id=item.version.version_id[:MAX_VERSION_TEXT],
            version_name=item.version.name[:MAX_VERSION_TEXT],
            file_name=item.file_name,
            size_bytes=item.file.size,
            algorithm=item.file.algorithm,
            digest=item.file.digest,
        )
        for item in result.installed
    ]


class _NoVersionError(Exception):
    pass


def install_performance_mods(
    catalog: PluginCatalog,
    client: httpx2.Client,
    server_dir: Path,
    software: ServerSoftware,
    minecraft_version: str,
    *,
    cancel: threading.Event | None = None,
    present: Collection[str] = frozenset(),
) -> PerformanceResult:
    """The table's mods for this loader in ``mods/``; ``present`` are the project
    ids the server already has (not installed again). Cancelling raises."""
    return install_addons(
        catalog,
        client,
        server_dir,
        software,
        minecraft_version,
        mods_for(software),
        cancel=cancel,
        present=present,
    )


def install_addons(
    catalog: PluginCatalog,
    client: httpx2.Client,
    server_dir: Path,
    software: ServerSoftware,
    minecraft_version: str,
    mods: Sequence[PerformanceMod],
    *,
    cancel: threading.Event | None = None,
    present: Collection[str] = frozenset(),
) -> PerformanceResult:
    """``mods`` (and their required dependencies) in the software's folder:
    ``mods/``, or ``plugins/`` on Paper. Cancelling raises."""
    result = PerformanceResult()
    kind = _KINDS.get(software)
    if kind is None:
        return result
    done = set(present)

    def install(
        project_id: str,
        name: str,
        source: PluginSource = PluginSource.MODRINTH,
        version_id: str | None = None,
    ) -> CatalogVersion:
        versions = catalog.versions(source, project_id, minecraft_version)
        if version_id is not None:
            versions = [version for version in versions if version.version_id == version_id]
        version = choose(versions)
        if version is None or version.file is None:
            raise _NoVersionError
        file_name = _download(client, server_dir, version.file, kind, cancel)
        done.add(project_id)
        result.installed.append(
            PerformanceInstall(project_id, name, version, version.file, file_name, source)
        )
        return version

    for mod in mods:
        if software not in mod.loaders or mod.project_id in done:
            continue
        try:
            version = install(mod.project_id, mod.name, mod.source, mod.version_id)
        except _NoVersionError:
            result.missing.append(mod.name)
            continue
        except DownloadCancelledError:
            raise
        except ServiceError as exc:
            logger.warning("%s was not installed: %s", mod.name, exc.code)
            result.failed.append(mod.name)
            continue
        except Exception:
            logger.exception("%s was not installed", mod.name)
            result.failed.append(mod.name)
            continue
        for dependency in version.dependencies:
            if dependency.project_id is None or dependency.project_id in done:
                continue
            try:
                install(dependency.project_id, dependency.name, mod.source)
            except DownloadCancelledError:
                raise
            except _NoVersionError:
                result.missing.append(dependency.name)
            except Exception:
                logger.warning("Dependency %s was not installed", dependency.name, exc_info=True)
                result.failed.append(dependency.name)
    return result


def _download(
    client: httpx2.Client,
    server_dir: Path,
    file: CatalogFile,
    kind: AddonKind,
    cancel: threading.Event | None,
) -> str:
    file_name = jar_name(file.name)
    if file.size > MAX_BYTES:
        raise UnavailableError("source_invalid", f"{file_name} is unexpectedly large.")
    mods = server_dir / kind.folder
    if is_link(mods):
        raise ConflictError(
            "link_not_followed", f"{kind.folder}/ is a link: MineControl does not follow it."
        )
    target = mods / file_name
    for path in (target, mods / (file_name + DISABLED_SUFFIX)):
        if path.exists() or is_link(path):
            raise ConflictError("file_exists", f"{path.name} already exists in {kind.folder}/.")
    part = server_dir / PART
    try:
        download_verified(
            client,
            ExpectedFile(file.url, file.size, file.algorithm, file.digest),
            part,
            DOWNLOAD_HOSTS,
            cancel=cancel,
        )
        if kind.read(part).problem is not None:
            raise UnavailableError("package_invalid", f"{file_name} is not a mod for this server.")
        mods.mkdir(exist_ok=True)
        rename_with_retry(part, target)
    finally:
        part.unlink(missing_ok=True)
    return file_name
