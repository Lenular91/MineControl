"""The Linux package script (installer/build_linux.py, ADR 0065)."""

import io
import re
import sys
import tarfile
from pathlib import Path

import pytest

INSTALLER = Path(__file__).resolve().parents[3] / "installer"
sys.path.insert(0, str(INSTALLER))
import build_linux  # type: ignore[import-not-found]  # noqa: E402

ROOT = "MineControl-linux-9.9.9"


@pytest.fixture
def package(tmp_path: Path) -> dict[str, tarfile.TarInfo]:
    python = tmp_path / "python.tar.gz"
    with tarfile.open(python, "w:gz") as archive:
        binary = tarfile.TarInfo("python/bin/python3.12")
        binary.size, binary.mode, binary.uid = 4, 0o755, 1000
        archive.addfile(binary, io.BytesIO(b"\x7fELF"))
        for name, kind, target in (
            ("python/bin/python3", tarfile.SYMTYPE, "python3.12"),
            ("python/bin/copy", tarfile.LNKTYPE, "python/bin/python3.12"),
        ):
            link = tarfile.TarInfo(name)
            link.type, link.linkname = kind, target
            archive.addfile(link)
    packages = tmp_path / "site-packages"
    (packages / "minecontrol" / "__pycache__").mkdir(parents=True)
    (packages / "minecontrol" / "main.py").write_text("")
    (packages / "minecontrol" / "__pycache__" / "main.pyc").write_text("")
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text("")
    output = tmp_path / f"{ROOT}.tar.gz"
    build_linux.write_package(python, packages, frontend, output)
    with tarfile.open(output) as archive:
        archive.extractall(tmp_path / "out", filter="tar", members=_files(archive))
        return {member.name.removeprefix(f"{ROOT}/"): member for member in archive}


def _files(archive: tarfile.TarFile) -> list[tarfile.TarInfo]:
    """Not the symbolic link: Windows may refuse to make one."""
    return [member for member in archive if not member.issym()]


def test_python_keeps_its_links_and_rights(package: dict[str, tarfile.TarInfo]) -> None:
    assert package["python/bin/python3.12"].mode == 0o755
    assert package["python/bin/python3"].linkname == "python3.12"
    assert package["python/bin/copy"].linkname == f"{ROOT}/python/bin/python3.12"


def test_everything_belongs_to_root(package: dict[str, tarfile.TarInfo]) -> None:
    assert {(member.uid, member.gid) for member in package.values()} == {(0, 0)}


def test_the_application_is_complete(package: dict[str, tarfile.TarInfo]) -> None:
    program = "python/lib/python3.12/site-packages/minecontrol/main.py"
    assert {program, "frontend/index.html", "minecontrol.service"} <= package.keys()
    assert package["install.sh"].mode == 0o755
    assert package[program].mode == 0o644
    assert not [name for name in package if "__pycache__" in name]


def test_linux_files_have_linux_line_endings() -> None:
    for name in ("install.sh", "minecontrol.service"):
        assert b"\r" not in (INSTALLER / "linux" / name).read_bytes()


def test_the_script_and_the_service_agree_on_the_port() -> None:
    script = (INSTALLER / "linux" / "install.sh").read_text(encoding="utf-8")
    service = (INSTALLER / "linux" / "minecontrol.service").read_text(encoding="utf-8")
    port = re.search(r"^PORT=(\d+)$", script, re.M)
    assert port is not None
    assert f"MINECONTROL_PORT={port.group(1)}\n" in service
    assert "KillMode=process\n" in service  # systemd never kills a Minecraft server
