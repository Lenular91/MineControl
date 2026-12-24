"""Installing a NeoForge server with NeoForge's own installer (ADR 0026).

The installer is downloaded, checked and run as ``services/loader_install.py``
says, from ``maven.neoforged.net``. The server then starts from the launch
arguments the installer writes
(``libraries/net/neoforged/neoforge/<build>/win_args.txt``,
or ``unix_args.txt``).
"""

import threading
from collections.abc import Callable
from pathlib import Path

import httpx2

from minecontrol.core.system import LOADER_ARGS_FILE
from minecontrol.services.downloads import DownloadProgress
from minecontrol.services.errors import UnavailableError
from minecontrol.services.loader_install import (
    INSTALLERS_DIR,
    LoaderInstaller,
    Popen,
    install_loader,
    installer_environment,
)
from minecontrol.services.neoforge import parse_build

__all__ = [
    "ARGS_FOLDER",
    "INSTALLERS_DIR",
    "NEOFORGE",
    "args_file",
    "install_neoforge",
    "installer_environment",
    "installer_log",
    "installer_url",
]

MAVEN_URL = "https://maven.neoforged.net/releases/net/neoforged/neoforge"
INSTALLER_HOSTS = frozenset({"maven.neoforged.net"})
ARGS_FOLDER = "libraries/net/neoforged/neoforge/"
NEOFORGE = LoaderInstaller("NeoForge", "neoforge", MAVEN_URL, "neoforge", INSTALLER_HOSTS)


def _check_version(version: str) -> str:
    if parse_build(version) is None:
        raise UnavailableError("source_invalid", f"Invalid NeoForge build: {version!r}.")
    return version


def installer_url(version: str) -> str:
    return NEOFORGE.installer_url(_check_version(version))


def args_file(version: str) -> str:
    """The launch arguments the installer writes, relative to the server folder."""
    return f"{ARGS_FOLDER}{_check_version(version)}/{LOADER_ARGS_FILE}"


def installer_log(version: str) -> str:
    return NEOFORGE.installer_log(_check_version(version))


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
    install_loader(
        client,
        NEOFORGE,
        _check_version(version),
        args_file(version),
        directory,
        java,
        cache_dir,
        progress=progress,
        installing=installing,
        cancel=cancel,
        disk_free=disk_free,
        popen=popen,
    )
