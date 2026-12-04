"""Server jars: which file a server needs, and its verified installation.

- Vanilla: the ``server`` download of Mojang's version document, checked
  against its SHA-1 (the only checksum Mojang publishes; HTTPS proves where it
  comes from).
- Paper: the latest STABLE build from Fill v3, checked against its SHA-256.
  Experimental builds are never installed.

The jar is always stored as ``server.jar`` in the server folder, so launching
does not depend on the software. It is written next to its final place, then
renamed: a server folder never holds half a jar. Nothing is executed here.
"""

import logging
import shutil
import threading
import uuid
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import httpx2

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
from minecontrol.services.paper import PaperCatalog

logger = logging.getLogger(__name__)

SERVER_JAR = "server.jar"
# Mojang serves jars from piston-data (launcher.mojang.com for old versions);
# Paper from its Fill object storage.
JAR_HOSTS = frozenset({"piston-data.mojang.com", "launcher.mojang.com", "fill-data.papermc.io"})
DISK_MARGIN = 2  # free space needed: jar size x DISK_MARGIN (download + replaced jar)


@dataclass(frozen=True, slots=True)
class ServerJar:
    software: ServerSoftware
    minecraft_version: str
    build: int | None  # Paper build number
    file: ExpectedFile


class ServerJarResolver:
    def __init__(self, mojang: MojangCatalog, paper: PaperCatalog) -> None:
        self.mojang = mojang
        self.paper = paper

    def resolve(self, software: ServerSoftware, minecraft_version: str) -> ServerJar:
        """The jar to install; NotFoundError if this software has none for the version."""
        if software is ServerSoftware.VANILLA:
            detail = self.mojang.version(minecraft_version)
            if detail.server is None:
                raise NotFoundError(
                    "server_jar_not_available", "Mojang publishes no server for this version."
                )
            return ServerJar(
                software=software,
                minecraft_version=minecraft_version,
                build=None,
                file=ExpectedFile(
                    detail.server.url, detail.server.size, "sha1", detail.server.sha1
                ),
            )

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
    directory.mkdir(parents=True, exist_ok=True)
    free = (disk_free or (lambda path: shutil.disk_usage(path).free))(directory)
    if free < jar.file.size * DISK_MARGIN:
        raise RuleViolationError(
            "not_enough_space", "Not enough free disk space to install this server."
        )

    part = directory / f".{uuid.uuid4().hex}.jar.part"
    target = directory / SERVER_JAR
    try:
        download_verified(client, jar.file, part, JAR_HOSTS, progress=progress, cancel=cancel)
        if not zipfile.is_zipfile(part):
            raise UnavailableError("package_invalid", "The downloaded server is not a jar file.")
        try:
            rename_with_retry(part, target, replace=True)
        except PermissionError as exc:
            raise ConflictError(
                "server_files_in_use", "The server files are in use: stop the server first."
            ) from exc
    finally:
        part.unlink(missing_ok=True)
    logger.info("Installed %s %s in %s", jar.software, jar.minecraft_version, directory)
    return target
