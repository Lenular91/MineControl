"""Installing a NeoForge server with NeoForge's own installer (ADR 0026).

NeoForge patches Minecraft's own jar (binary patches, remapping): only its
installer, a Java program, knows how. It is the one program MineControl runs
while installing a server, under these rules:

- the installer comes from ``maven.neoforged.net`` only, over HTTPS, and is
  checked against the sha512 published next to it before it is run;
- it runs with a Java runtime MineControl manages, from an argument list
  (``-jar <installer> --installServer <folder>``, never a shell), in the
  server's folder, with no window, no input and no inherited ``JAVA_TOOL_OPTIONS``;
- it is stopped if the installation is cancelled or takes too long (it is an
  installer, not a Minecraft server: nothing is lost);
- it downloads Mojang's jar and the libraries itself, from Mojang,
  ``libraries.minecraft.net`` and ``maven.neoforged.net``, and checks each one
  against the checksum its profile gives (its log says so);
- success is checked on disk: the launch arguments it writes
  (``libraries/net/neoforged/neoforge/<build>/win_args.txt``) must be there.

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
from minecontrol.services.neoforge import parse_build

logger = logging.getLogger(__name__)

MAVEN_URL = "https://maven.neoforged.net/releases/net/neoforged/neoforge"
INSTALLER_HOSTS = frozenset({"maven.neoforged.net"})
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


def _check_version(version: str) -> str:
    if parse_build(version) is None:
        raise UnavailableError("source_invalid", f"Invalid NeoForge build: {version!r}.")
    return version


def installer_url(version: str) -> str:
    version = _check_version(version)
    return f"{MAVEN_URL}/{version}/neoforge-{version}-installer.jar"


ARGS_FOLDER = "libraries/net/neoforged/neoforge/"


def args_file(version: str) -> str:
    """The launch arguments the installer writes, relative to the server folder."""
    return f"{ARGS_FOLDER}{_check_version(version)}/win_args.txt"


def installer_log(version: str) -> str:
    return f"neoforge-{_check_version(version)}-installer.jar.log"


def _trusted(url: str) -> None:
    parsed = httpx2.URL(url)
    if parsed.scheme != "https" or parsed.host not in INSTALLER_HOSTS:
        raise UnavailableError("package_invalid", f"Untrusted download: {url!r}.")


def installer_file(client: httpx2.Client, version: str) -> ExpectedFile:
    """The installer to download: its sha512 and size, as NeoForge's Maven publishes them."""
    url = installer_url(version)
    try:
        response = client.get(f"{url}.sha512")
        _trusted(str(response.url))
        if response.status_code == 404:
            raise UnavailableError(
                "neoforge_installer_not_found", f"NeoForge publishes no installer for {version}."
            )
        response.raise_for_status()
        words = response.content[:1024].decode("ascii", "replace").split()
        if not words or not _SHA512.fullmatch(words[0].lower()):
            raise UnavailableError("source_invalid", "NeoForge's installer has no checksum.")
        head = client.head(url)
        _trusted(str(head.url))
        head.raise_for_status()
        size = int(head.headers.get("content-length", "0"))
    except (httpx2.HTTPError, ValueError) as exc:
        raise UnavailableError(
            "download_failed", "NeoForge's repository could not be reached."
        ) from exc
    if not 0 < size <= MAX_INSTALLER_BYTES:
        raise UnavailableError("source_invalid", "Unexpected size for NeoForge's installer.")
    return ExpectedFile(url, size, "sha512", words[0].lower())


def installer_environment(environ: Mapping[str, str]) -> dict[str, str]:
    return {key: value for key, value in environ.items() if key.upper() not in IGNORED_ENVIRONMENT}


def run_installer(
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
        raise UnavailableError(
            "neoforge_install_failed", "Java could not run NeoForge's installer."
        ) from exc
    deadline = clock() + timeout
    while process.poll() is None:
        if cancel.is_set() or clock() > deadline:
            process.kill()  # an installer, not a Minecraft server: nothing to save
            process.wait()
            if cancel.is_set():
                raise DownloadCancelledError
            raise UnavailableError(
                "neoforge_install_failed", "NeoForge's installer took too long and was stopped."
            )
        cancel.wait(POLL_SECONDS)
    return process.returncode


def install_neoforge(
    client: httpx2.Client,
    version: str,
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
    """Download and check the installer, run it into ``directory``, check the result."""
    cancel = cancel or threading.Event()
    directory.mkdir(parents=True, exist_ok=True)
    free = (disk_free or (lambda path: shutil.disk_usage(path).free))(directory)
    if free < NEEDED_SPACE:
        raise RuleViolationError(
            "not_enough_space", "Not enough free disk space to install this server."
        )
    expected = installer_file(client, version)
    folder = cache_dir / INSTALLERS_DIR
    folder.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex
    part = folder / f".{token}.jar.part"
    installer = folder / f"{token}-neoforge-{_check_version(version)}-installer.jar"
    try:
        download_verified(client, expected, part, INSTALLER_HOSTS, progress=progress, cancel=cancel)
        rename_with_retry(part, installer)
        if installing is not None:
            installing()
        code = run_installer(
            java, installer, directory, cancel=cancel, popen=popen or subprocess.Popen
        )
    finally:
        part.unlink(missing_ok=True)
        installer.unlink(missing_ok=True)
    # The installer names its log after itself: give it a stable name.
    written_log = directory / f"{installer.name}.log"
    if written_log.is_file():
        rename_with_retry(written_log, directory / installer_log(version), replace=True)
    if code != 0:
        raise UnavailableError(
            "neoforge_install_failed",
            f"NeoForge's installer failed (code {code}); see {installer_log(version)}.",
        )
    if not (directory / args_file(version)).is_file():
        raise UnavailableError(
            "neoforge_install_failed",
            "NeoForge's installer did not write its launch arguments; "
            f"see {installer_log(version)}.",
        )
    logger.info("Installed NeoForge %s in %s", version, directory)
