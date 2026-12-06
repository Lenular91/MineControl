"""Fabric API, installed with a new Fabric server when the user keeps it (ADR 0024).

Most Fabric mods need Fabric API, so the creation wizard offers it, checked.
It is installed by the server's own installation job, after the server's
files and before the server is marked installed:

- the version is the newest one Modrinth lists for Fabric and the server's
  Minecraft version, preferring a release, then a beta, then an alpha;
- the jar comes from Modrinth's CDN, must match its SHA-512, and must be the
  mod ``fabric-api``; it goes to ``mods/`` and is remembered like any mod
  installed from the catalogue, so its updates are proposed later;
- while the job runs no other change can touch the server's files, so no
  lock is needed. A failure never fails the server's installation: the
  caller records it and the user can install Fabric API from the Mods tab.
"""

import threading
from dataclasses import dataclass
from pathlib import Path

import httpx2

from minecontrol.core.paths import UnsafePathError, validate_component
from minecontrol.db.models import PluginSource
from minecontrol.services.downloads import ExpectedFile, download_verified, rename_with_retry
from minecontrol.services.errors import ConflictError, NotFoundError, UnavailableError
from minecontrol.services.file_browser import is_link
from minecontrol.services.mods import MODS_DIR, read_mod
from minecontrol.services.plugin_catalog import (
    DOWNLOAD_HOSTS,
    CatalogFile,
    CatalogVersion,
    PluginCatalog,
    VersionChannel,
)
from minecontrol.services.plugins import DISABLED_SUFFIX, JAR_SUFFIX

PROJECT_ID = "P7dR8mSH"  # Fabric API on Modrinth
MOD_ID = "fabric-api"
MAX_BYTES = 64 * 1024 * 1024
PART = ".fabric-api.jar.part"  # at the top of the server folder: cleaned by recover()
_PREFERENCE = (VersionChannel.RELEASE, VersionChannel.BETA, VersionChannel.ALPHA)


@dataclass(frozen=True, slots=True)
class FabricApiInstalled:
    version: CatalogVersion
    file: CatalogFile
    file_name: str
    name: str  # as the mod names itself


def choose(versions: list[CatalogVersion]) -> CatalogVersion | None:
    """The newest installable version, a release if there is one."""
    for channel in _PREFERENCE:
        for version in versions:  # newest first
            if version.channel is channel and version.file is not None:
                return version
    return None


def install_fabric_api(
    catalog: PluginCatalog,
    client: httpx2.Client,
    server_dir: Path,
    minecraft_version: str,
    *,
    cancel: threading.Event | None = None,
) -> FabricApiInstalled:
    versions = catalog.versions(PluginSource.MODRINTH, PROJECT_ID, minecraft_version)
    version = choose(versions)
    if version is None or version.file is None:
        raise NotFoundError(
            "mod_version_not_found", f"No Fabric API for Minecraft {minecraft_version}."
        )
    file = version.file
    file_name = _jar_name(file.name)
    if file.size > MAX_BYTES:
        raise UnavailableError("source_invalid", "Fabric API is unexpectedly large.")
    mods = server_dir / MODS_DIR
    if is_link(mods):
        raise ConflictError("link_not_followed", "mods/ is a link: MineControl does not follow it.")
    target = mods / file_name
    for path in (target, mods / (file_name + DISABLED_SUFFIX)):
        if path.exists() or is_link(path):
            raise ConflictError("file_exists", f"{path.name} already exists in mods/.")
    part = server_dir / PART
    try:
        download_verified(
            client,
            ExpectedFile(file.url, file.size, file.algorithm, file.digest),
            part,
            DOWNLOAD_HOSTS,
            cancel=cancel,
        )
        info = read_mod(part)
        if info.problem is not None or info.mod_id != MOD_ID:
            raise UnavailableError("package_invalid", "The downloaded file is not Fabric API.")
        mods.mkdir(exist_ok=True)
        rename_with_retry(part, target)
    finally:
        part.unlink(missing_ok=True)
    return FabricApiInstalled(version, file, file_name, info.name or "Fabric API")


def _jar_name(name: str) -> str:
    try:
        validate_component(name)
    except UnsafePathError as exc:
        raise UnavailableError("source_invalid", f"Unusable file name: {name[:100]!r}") from exc
    if not name.casefold().endswith(JAR_SUFFIX):
        raise UnavailableError("source_invalid", f"{name[:100]} is not a .jar file.")
    return name
