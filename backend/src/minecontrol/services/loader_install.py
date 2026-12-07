"""Installing a server with its loader's official installer: NeoForge (ADR 0026)
and Forge (ADR 0027).

NeoForge and Forge patch Minecraft's own jar (binary patches, remapping): only
their installer, a Java program, knows how. It is the one program MineControl
runs while installing a server, under these rules:

- the installer comes from the loader's own Maven repository only, over HTTPS,
  and is checked against the sha512 published next to it before it is run;
- it runs with a Java runtime MineControl manages, from an argument list
  (``-jar <installer> --installServer <folder>``, never a shell), in the
  server's folder, with no window, no input and no inherited ``JAVA_TOOL_OPTIONS``;
- it is stopped if the installation is cancelled or takes too long (it is an
  installer, not a Minecraft server: nothing is lost);
- it downloads Mojang's jar and the libraries itself, from Mojang,
  ``libraries.minecraft.net`` and the loader's Maven, and checks each one
  against the checksum its profile gives (its log says so);
- success is checked on disk: the file the server is launched from must be
  there (``launch``: its launch arguments, or Forge's jar before 1.17).

The installer jar is kept in ``cache/installers`` only while it runs; its log
(``<installer>.log``) stays in the server's folder, for diagnosis.
"""

import logging
import os
import re
import shutil
import subprocess
import threading
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import httpx2

from minecontrol.services.downloads import (
    DownloadCancelledError,
    DownloadProgress,
    ExpectedFile,
    download_verified,
    rename_with_retry,
)
from minecontrol.services.errors import RuleViolationError, UnavailableError

logger = logging.getLogger(__name__)

INSTALLERS_DIR = "installers"  # in the cache folder
MAX_INSTALLER_BYTES = 64 * 1024 * 1024
INSTALL_TIMEOUT_SECONDS = 15 * 60
NEEDED_SPACE = 1024**3  # Mojang's jar, libraries and the patched jar: ~150 MB, with margin
POLL_SECONDS = 0.5
# Options a user may have set for every Java program: not for this one.
IGNORED_ENVIRONMENT = frozenset({"JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS"})
ISOLATED = (
    subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
)
_SHA512 = re.compile(r"[0-9a-f]{128}")

Popen = Callable[..., subprocess.Popen[bytes]]


@dataclass(frozen=True, slots=True)
class LoaderInstaller:
    """Where a loader's installer comes from, and how its errors are named."""

    name: str  # in messages: NeoForge, Forge
    code: str  # in error codes: neoforge_install_failed, forge_installer_not_found…
    maven_url: str  # <maven_url>/<version>/<artifact>-<version>-installer.jar
    artifact: str
    hosts: frozenset[str]

    def installer_name(self, version: str) -> str:
        """``version`` is the artifact's version on the Maven, already checked by the caller."""
        return f"{self.artifact}-{version}-installer.jar"

    def installer_url(self, version: str) -> str:
        return f"{self.maven_url}/{version}/{self.installer_name(version)}"

    def installer_log(self, version: str) -> str:
        return f"{self.installer_name(version)}.log"

    def failed(self, message: str) -> UnavailableError:
        return UnavailableError(f"{self.code}_install_failed", message)


def _trusted(loader: LoaderInstaller, url: str) -> None:
    parsed = httpx2.URL(url)
    if parsed.scheme != "https" or parsed.host not in loader.hosts:
        raise UnavailableError("package_invalid", f"Untrusted download: {url!r}.")


def installer_file(client: httpx2.Client, loader: LoaderInstaller, version: str) -> ExpectedFile:
    """The installer to download: its sha512 and size, as the loader's Maven publishes them."""
    url = loader.installer_url(version)
    try:
        response = client.get(f"{url}.sha512")
        _trusted(loader, str(response.url))
        if response.status_code == 404:
            raise UnavailableError(
                f"{loader.code}_installer_not_found",
                f"{loader.name} publishes no installer for {version}.",
            )
        response.raise_for_status()
        words = response.content[:1024].decode("ascii", "replace").split()
        if not words or not _SHA512.fullmatch(words[0].lower()):
            raise UnavailableError("source_invalid", f"{loader.name}'s installer has no checksum.")
        head = client.head(url)
        _trusted(loader, str(head.url))
        head.raise_for_status()
        size = int(head.headers.get("content-length", "0"))
    except (httpx2.HTTPError, ValueError) as exc:
        raise UnavailableError(
            "download_failed", f"{loader.name}'s repository could not be reached."
        ) from exc
    if not 0 < size <= MAX_INSTALLER_BYTES:
        raise UnavailableError("source_invalid", f"Unexpected size for {loader.name}'s installer.")
    return ExpectedFile(url, size, "sha512", words[0].lower())


def installer_environment(environ: Mapping[str, str]) -> dict[str, str]:
    return {key: value for key, value in environ.items() if key.upper() not in IGNORED_ENVIRONMENT}


def run_installer(
    loader: LoaderInstaller,
    java: Path,
    installer: Path,
    directory: Path,
    *,
    cancel: threading.Event,
    timeout: float = INSTALL_TIMEOUT_SECONDS,
    popen: Popen = subprocess.Popen,
    clock: Callable[[], float] = time.monotonic,
) -> int:
    """Run the installer into ``directory``; return its exit code."""
    command: Sequence[str] = [
        str(java),
        "-jar",
        str(installer),
        "--installServer",
        str(directory),
    ]
    try:
        process = popen(  # argument list, no shell
            command,
            cwd=directory,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=ISOLATED,
            env=installer_environment(os.environ),
        )
    except OSError as exc:
        raise loader.failed(f"Java could not run {loader.name}'s installer.") from exc
    deadline = clock() + timeout
    while process.poll() is None:
        if cancel.is_set() or clock() > deadline:
            process.kill()  # an installer, not a Minecraft server: nothing to save
            process.wait()
            if cancel.is_set():
                raise DownloadCancelledError
            raise loader.failed(f"{loader.name}'s installer took too long and was stopped.")
        cancel.wait(POLL_SECONDS)
    return process.returncode


def install_loader(
    client: httpx2.Client,
    loader: LoaderInstaller,
    version: str,
    launch: str,
    directory: Path,
    java: Path,
    cache_dir: Path,
    *,
    progress: DownloadProgress | None = None,
    installing: Callable[[], None] | None = None,
    cancel: threading.Event | None = None,
    disk_free: Callable[[Path], int] | None = None,
    popen: Popen | None = None,
) -> None:
    """Download and check the installer, run it into ``directory``, check that
    ``launch`` (relative to ``directory``) was written."""
    cancel = cancel or threading.Event()
    directory.mkdir(parents=True, exist_ok=True)
    free = (disk_free or (lambda path: shutil.disk_usage(path).free))(directory)
    if free < NEEDED_SPACE:
        raise RuleViolationError(
            "not_enough_space", "Not enough free disk space to install this server."
        )
    expected = installer_file(client, loader, version)
    folder = cache_dir / INSTALLERS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    part = folder / f".{token}.jar.part"
    installer = folder / f"{token}-{loader.installer_name(version)}"
    try:
        download_verified(client, expected, part, loader.hosts, progress=progress, cancel=cancel)
        rename_with_retry(part, installer)
        if installing is not None:
            installing()
        code = run_installer(
            loader, java, installer, directory, cancel=cancel, popen=popen or subprocess.Popen
        )
    finally:
        part.unlink(missing_ok=True)
        installer.unlink(missing_ok=True)
    # The installer names its log after itself: give it a stable name.
    log = loader.installer_log(version)
    written_log = directory / f"{installer.name}.log"
    if written_log.is_file():
        rename_with_retry(written_log, directory / log, replace=True)
    if code != 0:
        raise loader.failed(f"{loader.name}'s installer failed (code {code}); see {log}.")
    if not (directory / launch).is_file():
        raise loader.failed(
            f"{loader.name}'s installer did not write what the server starts from; see {log}."
        )
    logger.info("Installed %s %s in %s", loader.name, version, directory)
