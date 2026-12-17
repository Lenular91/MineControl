"""The installer build script (installer/build_installer.py)."""

import importlib.util
import sys
from importlib.metadata import version
from pathlib import Path
from types import ModuleType

import pytest

BACKEND = Path(__file__).resolve().parents[2]
SCRIPT = BACKEND.parent / "installer" / "build_installer.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("build_installer", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["build_installer"] = module
    spec.loader.exec_module(module)
    return module


build = _load()


def test_bad_checksum_stops_the_build(tmp_path: Path) -> None:
    archive = tmp_path / "python.zip"
    archive.write_bytes(b"not python")
    with pytest.raises(build.BuildError, match="n'est pas utilisé"):
        build.verify_sha256(archive, build.PYTHON_EMBED_SHA256)


def test_good_checksum_passes(tmp_path: Path) -> None:
    archive = tmp_path / "file"
    archive.write_bytes(b"abc")
    build.verify_sha256(archive, "BA7816BF8F01CFEA414140DE5DAE2223B00361A396177A9CB410FF61F20015AD")


def test_site_packages_enabled_once(tmp_path: Path) -> None:
    pth = tmp_path / "python312._pth"
    pth.write_text("python312.zip\n.\n#import site\n", encoding="ascii")
    build.enable_site_packages(pth)
    build.enable_site_packages(pth)
    assert pth.read_text(encoding="ascii").splitlines() == [
        "python312.zip",
        ".",
        "Lib\\site-packages",
        "import site",
    ]


def test_runtime_requirements_have_no_dev_tools() -> None:
    text = build.runtime_requirements(BACKEND)
    assert "fastapi==" in text
    assert "pystray==" in text
    assert "--hash=sha256:" in text
    for dev_tool in ("pytest", "ruff", "mypy"):
        assert f"\n{dev_tool}==" not in text


def test_project_version() -> None:
    assert build.project_version(BACKEND) == version("minecontrol")


def test_missing_inno_setup_says_how_to_install(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(build.shutil, "which", lambda name: None)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("PROGRAMFILES(X86)", str(tmp_path))
    with pytest.raises(build.BuildError, match=r"winget install JRSoftware\.InnoSetup"):
        build.find_iscc()
