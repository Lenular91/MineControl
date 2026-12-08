"""Server jars: which file a server needs, and its verified installation.

- Vanilla: the ``server`` download of Mojang's version document, checked
  against its SHA-1 (the only checksum Mojang publishes; HTTPS proves where it
  comes from).
- Paper: the latest STABLE build from Fill v3, checked against its SHA-256.
  Experimental builds are never installed.
- Fabric (ADR 0024): Mojang's jar as ``minecraft-server.jar``, checked like
  Vanilla, and the libraries of the latest stable loader in ``libraries/``,
  each checked against the checksum Fabric publishes (in its profile, or the
  Maven repository's ``.sha512`` file). ``server.jar`` is then a launcher
  MineControl writes itself: a manifest naming Fabric's own launcher class and
  the libraries, nothing else. Fabric's installer is never run.
- NeoForge (ADR 0026): the latest stable build, set up by NeoForge's own
  installer (``services/neoforge_install.py``), the only program run while
  installing. It is not a jar to download here: ``file`` is None.
- Forge (ADR 0027): the recommended build, from Minecraft 1.13 on, set up the
  same way by Forge's own installer (``services/forge_install.py``).

The jar launched is ``server.jar`` in the server folder, except for NeoForge
and Forge, launched from what their installer writes. Each file is written next to its final
place, then renamed: a server folder never holds half a jar. Nothing is
executed here.
"""

import io
import logging
import re
import shutil
import threading
import uuid
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import httpx2

from minecontrol.core.paths import resolve_within
from minecontrol.db.models import ServerSoftware
from minecontrol.services.catalog import MojangCatalog
from minecontrol.services.downloads import (
    DownloadProgress,
    ExpectedFile,
    download_verified,
    rename_with_retry,
)
from minecontrol.services.errors import (
    ConflictError,
    NotFoundError,
    RuleViolationError,
    UnavailableError,
)
from minecontrol.services.fabric import FabricCatalog, FabricLibrary
from minecontrol.services.forge import ForgeCatalog, is_forge_build
from minecontrol.services.neoforge import NeoForgeCatalog, parse_build
from minecontrol.services.paper import PaperCatalog

logger = logging.getLogger(__name__)

SERVER_JAR = "server.jar"
VANILLA_JAR = "minecraft-server.jar"  # Fabric: Mojang's jar, loaded by Fabric
LIBRARIES_DIR = "libraries"
FABRIC_LAUNCHER_PROPERTIES = "fabric-server-launcher.properties"  # where Mojang's jar is
FABRIC_LAUNCH_PROPERTIES = "fabric-server-launch.properties"  # inside server.jar
FABRIC_LAUNCHER_CLASS = "net.fabricmc.loader.impl.launch.server.FabricServerLauncher"
# Mojang serves jars from piston-data (launcher.mojang.com for old versions);
# Paper from its Fill object storage; Fabric's libraries from its Maven.
JAR_HOSTS = frozenset(
    {
        "piston-data.mojang.com",
        "launcher.mojang.com",
        "fill-data.papermc.io",
        "maven.fabricmc.net",
    }
)
MAX_LIBRARY_BYTES = 64 * 1024 * 1024
MANIFEST_LINE_BYTES = 72  # the jar specification's limit
_SHA512 = re.compile(r"[0-9a-f]{128}")
DISK_MARGIN = 2  # free space needed: jar size x DISK_MARGIN (download + replaced jar)


@dataclass(frozen=True, slots=True)
class FabricParts:
    loader_version: str
    main_class: str
    libraries: tuple[FabricLibrary, ...]


@dataclass(frozen=True, slots=True)
class ServerJar:
    software: ServerSoftware
    minecraft_version: str
    build: int | None  # Paper build number
    file: ExpectedFile | None  # Fabric: Mojang's jar; NeoForge, Forge: None (their installer)
    fabric: FabricParts | None = field(default=None)
    neoforge: str | None = field(default=None)  # NeoForge build to install
    forge: str | None = field(default=None)  # Forge build to install (47.4.28)


class ServerJarResolver:
    def __init__(
        self,
        mojang: MojangCatalog,
        paper: PaperCatalog,
        fabric: FabricCatalog,
        neoforge: NeoForgeCatalog | None = None,
        forge: ForgeCatalog | None = None,
    ) -> None:
        self.mojang = mojang
        self.paper = paper
        self.fabric = fabric
        self.neoforge = neoforge
        self.forge = forge

    def _vanilla(self, minecraft_version: str) -> ExpectedFile:
        detail = self.mojang.version(minecraft_version)
        if detail.server is None:
            raise NotFoundError(
                "server_jar_not_available", "Mojang publishes no server for this version."
            )
        return ExpectedFile(detail.server.url, detail.server.size, "sha1", detail.server.sha1)

    def resolve(
        self, software: ServerSoftware, minecraft_version: str, *, loader: str | None = None
    ) -> ServerJar:
        """The jar to install; NotFoundError if this software has none for the version.
        ``loader`` (a modpack's own) asks for that exact loader rather than the
        one MineControl would pick: Fabric's latest stable loader, NeoForge's
        latest stable build, Forge's recommended build."""
        if software is ServerSoftware.VANILLA:
            return ServerJar(software, minecraft_version, None, self._vanilla(minecraft_version))
        if software is ServerSoftware.FABRIC:
            server = self.fabric.server(minecraft_version, loader)
            return ServerJar(
                software,
                minecraft_version,
                None,
                self._vanilla(minecraft_version),
                FabricParts(server.loader_version, server.main_class, server.libraries),
            )
        if software is ServerSoftware.NEOFORGE:
            if self.neoforge is None:
                raise UnavailableError("source_unreachable", "NeoForge is not configured.")
            if loader is not None:
                pinned = parse_build(loader)
                if pinned is None or pinned.minecraft_version != minecraft_version:
                    raise NotFoundError(
                        "neoforge_build_not_found",
                        f"NeoForge {loader} is not a build for Minecraft {minecraft_version}.",
                    )
                self._vanilla(minecraft_version)
                return ServerJar(software, minecraft_version, None, None, neoforge=loader)
            line = self.neoforge.line(minecraft_version)
            if line.stable is None:
                raise NotFoundError(
                    "neoforge_build_not_available",
                    "NeoForge has no stable build for this version (betas only).",
                )
            self._vanilla(minecraft_version)  # its installer needs Mojang's server
            return ServerJar(software, minecraft_version, None, None, neoforge=line.stable)
        if software is ServerSoftware.FORGE:
            if self.forge is None:
                raise UnavailableError("source_unreachable", "Forge is not configured.")
            if loader is not None:
                if not is_forge_build(loader):
                    raise NotFoundError(
                        "forge_build_not_found", f"{loader!r} is not a Forge build number."
                    )
                self.forge.line(minecraft_version)  # Forge must cover the version
                self._vanilla(minecraft_version)
                return ServerJar(software, minecraft_version, None, None, forge=loader)
            forge = self.forge.line(minecraft_version)
            if forge.recommended is None:
                raise NotFoundError(
                    "forge_build_not_available",
                    "Forge has no recommended build for this version yet.",
                )
            self._vanilla(minecraft_version)  # its installer needs Mojang's server
            return ServerJar(software, minecraft_version, None, None, forge=forge.recommended)

        build = self.paper.version(minecraft_version).stable_build
        if build is None:
            raise NotFoundError(
                "paper_build_not_available",
                "Paper has no stable build for this version (experimental builds only).",
            )
        return ServerJar(
            software=software,
            minecraft_version=minecraft_version,
            build=build.number,
            file=ExpectedFile(build.url, build.size, "sha256", build.sha256),
        )


def install_server_jar(
    client: httpx2.Client,
    jar: ServerJar,
    directory: Path,
    *,
    progress: DownloadProgress | None = None,
    cancel: threading.Event | None = None,
    disk_free: Callable[[Path], int] | None = None,
) -> Path:
    """Download, verify and put ``jar`` in place as ``directory/server.jar``."""
    if jar.file is None:
        raise ValueError("NeoForge and Forge are installed by their installer.")
    directory.mkdir(parents=True, exist_ok=True)
    files = [(SERVER_JAR, jar.file)]
    if jar.fabric is not None:
        files = [(VANILLA_JAR, jar.file)] + [
            (f"{LIBRARIES_DIR}/{library.path}", _library_file(client, library))
            for library in jar.fabric.libraries
        ]
    total = sum(file.size for _, file in files)
    free = (disk_free or (lambda path: shutil.disk_usage(path).free))(directory)
    if free < total * DISK_MARGIN:
        raise RuleViolationError(
            "not_enough_space", "Not enough free disk space to install this server."
        )

    done = 0
    for relative, file in files:

        def report(received: int, _size: int, before: int = done) -> None:
            if progress is not None:
                progress(before + received, total)

        _install_file(client, file, resolve_within(directory, relative), report, cancel)
        done += file.size
    if jar.fabric is not None:
        _write_fabric_launcher(directory, jar.fabric)
    logger.info("Installed %s %s in %s", jar.software, jar.minecraft_version, directory)
    return directory / SERVER_JAR


def _install_file(
    client: httpx2.Client,
    file: ExpectedFile,
    target: Path,
    progress: DownloadProgress,
    cancel: threading.Event | None,
) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.parent / f".{uuid.uuid4().hex}.jar.part"
    try:
        download_verified(client, file, part, JAR_HOSTS, progress=progress, cancel=cancel)
        if not zipfile.is_zipfile(part):
            raise UnavailableError("package_invalid", "The downloaded server is not a jar file.")
        _put(part, target)
    finally:
        part.unlink(missing_ok=True)


def _put(part: Path, target: Path) -> None:
    try:
        rename_with_retry(part, target, replace=True)
    except PermissionError as exc:
        raise ConflictError(
            "server_files_in_use", "The server files are in use: stop the server first."
        ) from exc


def _trusted(url: str) -> httpx2.URL:
    parsed = httpx2.URL(url)
    if parsed.scheme != "https" or parsed.host not in JAR_HOSTS:
        raise UnavailableError("package_invalid", f"Untrusted download: {url!r}.")
    return parsed


def _library_file(client: httpx2.Client, library: FabricLibrary) -> ExpectedFile:
    """What to expect of a library: its checksum and size, asked to the repository
    when Fabric's profile does not give them."""
    _trusted(library.url)
    try:
        if library.algorithm is None or library.digest is None:
            response = client.get(f"{library.url}.sha512")
            _trusted(str(response.url))
            response.raise_for_status()
            words = response.content[:1024].decode("ascii", "replace").split()
            if not words or not _SHA512.fullmatch(words[0].lower()):
                raise UnavailableError("source_invalid", f"No checksum for {library.name}.")
            algorithm, digest = "sha512", words[0].lower()
        else:
            algorithm, digest = library.algorithm, library.digest
        size = library.size
        if size is None:
            head = client.head(library.url)
            _trusted(str(head.url))
            head.raise_for_status()
            size = int(head.headers.get("content-length", "0"))
    except (httpx2.HTTPError, ValueError) as exc:
        raise UnavailableError(
            "download_failed", f"Fabric's repository could not be reached for {library.name}."
        ) from exc
    if not 0 < size <= MAX_LIBRARY_BYTES or algorithm not in ("sha1", "sha256", "sha512"):
        raise UnavailableError("source_invalid", f"Unexpected size for {library.name}.")
    return ExpectedFile(library.url, size, algorithm, digest)  # type: ignore[arg-type]


def _manifest_line(line: str) -> bytes:
    """One manifest header, cut at 72 bytes; continuations start with a space."""
    data = line.encode("ascii")
    lines = [data[:MANIFEST_LINE_BYTES]]
    data = data[MANIFEST_LINE_BYTES:]
    while data:
        lines.append(b" " + data[: MANIFEST_LINE_BYTES - 1])
        data = data[MANIFEST_LINE_BYTES - 1 :]
    return b"\r\n".join(lines) + b"\r\n"


def fabric_launcher(parts: FabricParts) -> bytes:
    """``server.jar`` for Fabric: a manifest and Fabric's launch class name, no code.

    The same as the launcher Fabric's installer writes: Fabric's own launcher
    class, found in the libraries named on the class path.
    """
    class_path = " ".join(f"{LIBRARIES_DIR}/{library.path}" for library in parts.libraries)
    manifest = (
        _manifest_line("Manifest-Version: 1.0")
        + _manifest_line(f"Main-Class: {FABRIC_LAUNCHER_CLASS}")
        + _manifest_line(f"Class-Path: {class_path}")
        + b"\r\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as jar:
        jar.writestr("META-INF/MANIFEST.MF", manifest)
        jar.writestr(FABRIC_LAUNCH_PROPERTIES, f"launch.mainClass={parts.main_class}\n")
    return buffer.getvalue()


def _write_fabric_launcher(directory: Path, parts: FabricParts) -> None:
    """Written last: a launcher never names libraries that are not there yet."""
    settings = directory / FABRIC_LAUNCHER_PROPERTIES
    settings_part = directory / f".{uuid.uuid4().hex}.properties.part"
    part = directory / f".{uuid.uuid4().hex}.jar.part"
    try:
        settings_part.write_text(f"serverJar={VANILLA_JAR}\n", encoding="ascii")
        rename_with_retry(settings_part, settings, replace=True)
        part.write_bytes(fabric_launcher(parts))
        _put(part, directory / SERVER_JAR)
    finally:
        settings_part.unlink(missing_ok=True)
        part.unlink(missing_ok=True)
