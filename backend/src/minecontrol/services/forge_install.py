"""Installing a Forge server with Forge's own installer (ADR 0027).

The installer is downloaded, checked and run as ``services/loader_install.py``
says, from ``maven.minecraftforge.net``. Forge names its builds after the
Minecraft version (``1.20.1-47.4.28``); MineControl keeps the Forge build
alone (``47.4.28``) as the server's ``loader_version``.

What the server starts from depends on the Minecraft version:

- 1.17 on: the launch arguments the installer writes, as NeoForge's
  (``libraries/net/minecraftforge/forge/<mc>-<build>/win_args.txt``, or
  ``unix_args.txt``);
- 1.13 to 1.16.5: the jar the installer writes in the server's folder
  (``forge-<mc>-<build>.jar``), started with ``-jar``.
"""

import re
import threading
from collections.abc import Callable
from pathlib import Path

import httpx2

from minecontrol.core.system import LOADER_ARGS_FILE
from minecontrol.services.downloads import DownloadProgress
from minecontrol.services.errors import UnavailableError
from minecontrol.services.forge import is_supported
from minecontrol.services.loader_install import LoaderInstaller, Popen, install_loader

MAVEN_URL = "https://maven.minecraftforge.net/net/minecraftforge/forge"
INSTALLER_HOSTS = frozenset({"maven.minecraftforge.net"})
ARGS_FOLDER = "libraries/net/minecraftforge/forge/"
FIRST_ARGS_FILE = (1, 17)  # before: a jar started with -jar
FORGE = LoaderInstaller("Forge", "forge", MAVEN_URL, "forge", INSTALLER_HOSTS)
_MINECRAFT = re.compile(r"(?:1\.[0-9]{1,2}|[2-9][0-9])(?:\.[0-9]{1,2}){0,2}")
_BUILD = re.compile(r"[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,6}(?:\.[0-9]{1,6})?")


def maven_version(minecraft_version: str, build: str) -> str:
    """Forge's own name for a build: ``1.20.1-47.4.28``."""
    if (
        _MINECRAFT.fullmatch(minecraft_version) is None
        or not is_supported(minecraft_version)
        or _BUILD.fullmatch(build) is None
    ):
        raise UnavailableError(
            "source_invalid", f"Invalid Forge build: {minecraft_version!r}, {build!r}."
        )
    return f"{minecraft_version}-{build}"


def uses_args_file(minecraft_version: str) -> bool:
    parts = tuple(int(part) for part in minecraft_version.split("."))
    return parts[0] > 1 or parts[:2] >= FIRST_ARGS_FILE


def launch_file(minecraft_version: str, build: str) -> str:
    """What the server starts from, relative to its folder."""
    version = maven_version(minecraft_version, build)
    if uses_args_file(minecraft_version):
        return f"{ARGS_FOLDER}{version}/{LOADER_ARGS_FILE}"
    return f"forge-{version}.jar"


def installer_url(minecraft_version: str, build: str) -> str:
    return FORGE.installer_url(maven_version(minecraft_version, build))


def installer_log(minecraft_version: str, build: str) -> str:
    return FORGE.installer_log(maven_version(minecraft_version, build))


def install_forge(
    client: httpx2.Client,
    minecraft_version: str,
    build: str,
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
        FORGE,
        maven_version(minecraft_version, build),
        launch_file(minecraft_version, build),
        directory,
        java,
        cache_dir,
        progress=progress,
        installing=installing,
        cancel=cancel,
        disk_free=disk_free,
        popen=popen,
    )
