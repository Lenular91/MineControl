"""Jars of Paper, as MineControl reads them."""

import hashlib
import zipfile
from pathlib import Path


def _inner(path: Path, *, knows: bool, mark: str = "") -> str:
    """The server that Paper writes at its first start. Returns its fingerprint."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        name = "net/minecraft/server/dedicated/DedicatedServerProperties.class"
        archive.writestr(name, b"\xca\xfe rcon.ip" if knows else b"\xca\xfe rcon.port")
        archive.writestr("mark", mark)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _launcher(folder: Path, version: str, digest: str) -> None:
    """``server.jar``, which tells the one server it runs."""
    folder.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(folder / "server.jar", "w") as archive:
        line = f"{digest}\t{version}\t{version}/paper-{version}.jar\n"
        archive.writestr("META-INF/versions.list", line)


def _paper(folder: Path, *, knows: bool = True, version: str = "26.1.2") -> Path:
    digest = _inner(folder / f"versions/{version}/paper-{version}.jar", knows=knows)
    _launcher(folder, version, digest)
    return folder
