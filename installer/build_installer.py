"""Build MineControl's Windows installer (ADR 0029).

Assembles ``installer/build/MineControl/``:
- ``python/``: the official embeddable Python from python.org, checked against
  a pinned SHA-256, with MineControl and its locked runtime dependencies
  (hashes checked, development tools never included);
- ``frontend/``: the built interface;
- ``MineControl.ico``.

Then Inno Setup turns that folder into ``dist/MineControl-Setup-<version>.exe``.

Run it through ``scripts\\build-installer.cmd``. Commands are always run as
argument lists, never through a shell.
"""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tomllib
import urllib.request
import zipfile
from collections.abc import Sequence
from pathlib import Path

PYTHON_VERSION = "3.12.10"  # last 3.12 release with Windows binaries
# Checked against python.org's sigstore bundle and SPDX file for this zip.
PYTHON_EMBED_SHA256 = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
PYTHON_EMBED_URL = (
    f"https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"
)

REPOSITORY = Path(__file__).resolve().parents[1]
INSTALLER_DIR = REPOSITORY / "installer"
CACHE_DIR = INSTALLER_DIR / "cache"
BUILD_DIR = INSTALLER_DIR / "build"
APP_NAME = "MineControl"


class BuildError(Exception):
    """The build cannot go on; the message says why, in French."""


def say(message: str) -> None:
    print(f"[MineControl] {message}", flush=True)


def run(command: Sequence[str | Path], cwd: Path | None = None) -> str:
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argument list, no shell
            [str(part) for part in command],
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except FileNotFoundError as exc:
        raise BuildError(f"Programme introuvable : {command[0]}") from exc
    except subprocess.CalledProcessError as exc:
        raise BuildError(
            f"La commande a échoué : {' '.join(str(p) for p in command)}\n{exc.stdout}{exc.stderr}"
        ) from exc
    return completed.stdout


def tool(name: str) -> str:
    """Path of a build tool (uv, npm); ``uv run`` exposes its own path as UV."""
    if name == "uv" and os.environ.get("UV"):
        return os.environ["UV"]
    found = shutil.which(name)
    if found is None:
        raise BuildError(f"{name} est introuvable : installez-le (voir le README).")
    return found


def verify_sha256(path: Path, expected: str) -> None:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected.lower():
        raise BuildError(
            f"Empreinte inattendue pour {path.name} : {digest} au lieu de {expected}. "
            "Le fichier n'est pas utilisé."
        )


def enable_site_packages(pth: Path) -> None:
    """Let the embeddable Python import from ``Lib\\site-packages`` (idempotent)."""
    lines = pth.read_text(encoding="ascii").splitlines()
    lines = [line for line in lines if line.strip() not in {"#import site", "import site"}]
    if "Lib\\site-packages" not in lines:
        lines.append("Lib\\site-packages")
    lines.append("import site")
    pth.write_text("\n".join(lines) + "\n", encoding="ascii")


def runtime_requirements(backend: Path) -> str:
    return run(
        [
            tool("uv"),
            "export",
            "--frozen",
            "--no-dev",
            "--no-emit-project",
            "--format",
            "requirements-txt",
        ],
        cwd=backend,
    )


def project_version(backend: Path) -> str:
    with (backend / "pyproject.toml").open("rb") as file:
        version: str = tomllib.load(file)["project"]["version"]
    return version


def download(url: str, sha256: str, name: str) -> Path:
    """The file, kept from one build to the next and checked at each of them."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    archive = CACHE_DIR / name
    if not archive.exists():
        say(f"Téléchargement de {name}...")
        partial = archive.with_name(f"{name}.part")
        with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 - fixed https addresses
            partial.write_bytes(response.read())
        partial.replace(archive)
    verify_sha256(archive, sha256)
    return archive


def download_python() -> Path:
    name = f"python-{PYTHON_VERSION}-embed-amd64.zip"
    return download(PYTHON_EMBED_URL, PYTHON_EMBED_SHA256, name)


def build_frontend(repo: Path) -> Path:
    say("Construction de l'interface...")
    frontend = repo / "frontend"
    npm = tool("npm")
    run([npm, "ci", "--no-audit", "--no-fund"], cwd=frontend)
    run([npm, "run", "--silent", "build:app"], cwd=frontend)
    return frontend / "dist"


def write_icon(png: Path, ico: Path) -> None:
    from PIL import Image

    with Image.open(png) as image:
        image.save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])


def install_packages(backend: Path, site_packages: Path, platform: str) -> None:
    """MineControl and its locked dependencies, for the system of ``platform``."""
    say("Installation des dépendances (versions et empreintes de uv.lock)...")
    uv = tool("uv")
    requirements = BUILD_DIR / "requirements.txt"
    requirements.write_text(runtime_requirements(backend), encoding="utf-8")
    target: list[str | Path] = [
        "--target",
        site_packages,
        "--python-platform",
        platform,
        "--python-version",
        "3.12",
        "--only-binary",
        ":all:",
    ]
    run([uv, "pip", "install", *target, "--require-hashes", "-r", requirements], cwd=backend)

    say("Installation de MineControl...")
    wheels = BUILD_DIR / "wheel"
    if wheels.exists():
        shutil.rmtree(wheels)
    run([uv, "build", "--wheel", "--out-dir", wheels], cwd=backend)
    wheel = next(wheels.glob("minecontrol-*.whl"))
    run([uv, "pip", "install", *target, "--no-deps", wheel], cwd=backend)


def build_app_folder(repo: Path, out: Path) -> Path:
    backend = repo / "backend"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    dist = build_frontend(repo)
    shutil.copytree(dist, out / "frontend")

    say("Préparation de Python...")
    python_dir = out / "python"
    with zipfile.ZipFile(download_python()) as archive:
        archive.extractall(python_dir)
    pth = next(python_dir.glob("python3*._pth"))
    enable_site_packages(pth)
    site_packages = python_dir / "Lib" / "site-packages"
    site_packages.mkdir(parents=True)

    install_packages(backend, site_packages, "x86_64-pc-windows-msvc")

    write_icon(
        backend / "src" / "minecontrol" / "desktop" / "MineControl.png", out / "MineControl.ico"
    )
    return out


def find_iscc() -> Path:
    """Inno Setup's compiler, installed per user or per machine by winget."""
    found = shutil.which("ISCC")
    candidates = [Path(found)] if found else []
    for base in (os.environ.get("LOCALAPPDATA"), os.environ.get("PROGRAMFILES(X86)")):
        if base:
            candidates.append(Path(base) / "Programs" / "Inno Setup 6" / "ISCC.exe")
            candidates.append(Path(base) / "Inno Setup 6" / "ISCC.exe")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise BuildError(
        "Inno Setup est introuvable. Installez-le avec : winget install JRSoftware.InnoSetup"
    )


def build_setup(iscc: Path, version: str) -> Path:
    say("Fabrication de l'installateur (Inno Setup)...")
    output = REPOSITORY / "dist"
    run(
        [
            iscc,
            "/Q",
            f"/DAppVersion={version}",
            f"/DSourceDir={BUILD_DIR / APP_NAME}",
            f"/O{output}",
            INSTALLER_DIR / "MineControl.iss",
        ]
    )
    return output / f"MineControl-Setup-{version}.exe"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fabrique l'installateur Windows de MineControl.")
    parser.add_argument(
        "--skip-installer",
        action="store_true",
        help="s'arrêter après le dossier d'application (sans Inno Setup)",
    )
    args = parser.parse_args(argv)
    try:
        version = project_version(REPOSITORY / "backend")
        say(f"Fabrication de MineControl {version}")
        app = build_app_folder(REPOSITORY, BUILD_DIR / APP_NAME)
        say(f"Dossier d'application prêt : {app}")
        if not args.skip_installer:
            setup = build_setup(find_iscc(), version)
            say(f"Installateur prêt : {setup}")
    except BuildError as exc:
        say(f"Échec : {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
