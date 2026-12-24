"""Build MineControl's Linux package (ADR 0065).

Makes ``dist/MineControl-linux-<version>.tar.gz``, to copy to a Debian machine:
- ``python/``: Python from python-build-standalone, checked against a pinned
  SHA-256, with MineControl and its locked dependencies;
- ``frontend/``: the built interface;
- ``install.sh`` and ``minecontrol.service``.

It is built on Windows, and needs no Internet where it is installed. Python's
own archive is copied file by file into the package, never extracted here: it
holds links and executable files, which Windows would lose.

Run it through ``scripts\\build-linux.cmd``.
"""

import shutil
import sys
import tarfile
from pathlib import Path

from build_installer import (
    BUILD_DIR,
    INSTALLER_DIR,
    REPOSITORY,
    BuildError,
    build_frontend,
    download,
    install_packages,
    project_version,
    say,
)

PYTHON_VERSION = "3.12.16"
PYTHON_RELEASE = "20261201"
PYTHON_FILE = (
    f"cpython-{PYTHON_VERSION}+{PYTHON_RELEASE}-x86_64-unknown-linux-gnu-install_only_stripped"
    ".tar.gz"
)
PYTHON_URL = (
    "https://github.com/astral-sh/python-build-standalone/releases/download/"
    f"{PYTHON_RELEASE}/{PYTHON_FILE.replace('+', '%2B')}"
)
# From the SHA256SUMS file of that release.
PYTHON_SHA256 = "9c494efad4224aa6f6ed2e0083ff26abd2a743c6698451fd99758974b453a617"
PLATFORM = "x86_64-manylinux_2_28"  # Debian 10 and later
SITE_PACKAGES = "python/lib/python3.12/site-packages"
EXECUTABLES = ("install.sh",)


def _owned_by_root(member: tarfile.TarInfo) -> tarfile.TarInfo:
    member.uid = member.gid = 0
    member.uname = member.gname = "root"
    return member


def _plain(member: tarfile.TarInfo) -> tarfile.TarInfo | None:
    """Rights written by hand: those Windows gives mean nothing on Linux."""
    path = Path(member.name)
    if "__pycache__" in path.parts:
        return None
    member.mode = 0o755 if member.isdir() or path.name in EXECUTABLES else 0o644
    return _owned_by_root(member)


def write_package(python: Path, site_packages: Path, frontend: Path, output: Path) -> None:
    root = output.name.removesuffix(".tar.gz")
    partial = output.with_name(f"{output.name}.part")
    with tarfile.open(partial, "w:gz") as package:
        with tarfile.open(python) as archive:
            for member in archive:  # all under python/
                file = archive.extractfile(member) if member.isreg() else None
                if member.islnk():  # a hard link names its target from the root
                    member.linkname = f"{root}/{member.linkname}"
                member.name = f"{root}/{member.name}"
                package.addfile(_owned_by_root(member), file)
        package.add(site_packages, f"{root}/{SITE_PACKAGES}", filter=_plain)
        package.add(frontend, f"{root}/frontend", filter=_plain)
        for name in ("install.sh", "minecontrol.service"):
            package.add(INSTALLER_DIR / "linux" / name, f"{root}/{name}", filter=_plain)
    partial.replace(output)


def build() -> Path:
    backend = REPOSITORY / "backend"
    version = project_version(backend)
    say(f"Fabrication de MineControl {version} pour Linux")
    python = download(PYTHON_URL, PYTHON_SHA256, PYTHON_FILE)
    frontend = build_frontend(REPOSITORY)
    site_packages = BUILD_DIR / "linux" / "site-packages"
    if site_packages.exists():
        shutil.rmtree(site_packages)
    site_packages.mkdir(parents=True)
    install_packages(backend, site_packages, PLATFORM)
    say("Fabrication du paquet...")
    output = REPOSITORY / "dist" / f"MineControl-linux-{version}.tar.gz"
    output.parent.mkdir(exist_ok=True)
    write_package(python, site_packages, frontend, output)
    return output


def main() -> int:
    try:
        say(f"Paquet prêt : {build()}")
    except BuildError as exc:
        say(f"Échec : {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
