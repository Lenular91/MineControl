import subprocess
import sys
from pathlib import Path

import pytest

from minecontrol.core.paths import (
    DataDirectoryError,
    DataLayout,
    UnsafePathError,
    resolve_within,
    validate_component,
)

# --------------------------------------------------------------------------- resolve_within


@pytest.mark.parametrize("relative", ["world", "world/region", "world\\region\\r.0.0.mca"])
def test_resolve_within_accepts_paths_inside_root(tmp_path: Path, relative: str) -> None:
    resolved = resolve_within(tmp_path, relative)

    assert resolved.is_relative_to(tmp_path.resolve())


@pytest.mark.parametrize(
    "relative",
    [
        "",
        "..",
        "../outside",
        "..\\outside",
        "world/../../outside",
        "world/./level.dat",
        "a//b",
        "/etc/passwd",
        "\\Windows",
        "C:\\Windows\\System32",
        "C:relative",
        "\\\\server\\share\\file",
        "//server/share/file",
        "\\\\?\\C:\\Windows",
        "\\\\.\\PhysicalDrive0",
        "level.dat:hidden",  # NTFS alternate data stream
        "level.dat::$DATA",
    ],
)
def test_resolve_within_rejects_escapes_and_windows_tricks(tmp_path: Path, relative: str) -> None:
    with pytest.raises(UnsafePathError):
        resolve_within(tmp_path, relative)


@pytest.mark.skipif(sys.platform != "win32", reason="directory junctions are Windows-specific")
def test_resolve_within_rejects_junction_pointing_outside_root(tmp_path: Path) -> None:
    root = tmp_path / "root"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    # Junctions need no admin rights, unlike symlinks. Fixed, test-only arguments.
    subprocess.run(  # noqa: S603
        ["cmd", "/c", "mklink", "/J", str(root / "link"), str(outside)],  # noqa: S607
        check=True,
        capture_output=True,
    )

    with pytest.raises(UnsafePathError):
        resolve_within(root, "link/secret.txt")


# --------------------------------------------------------------------------- validate_component


@pytest.mark.parametrize("name", ["server.jar", "My World", "world_nether", "été", "a.b.c"])
def test_validate_component_accepts_regular_names(name: str) -> None:
    assert validate_component(name) == name


@pytest.mark.parametrize(
    "name",
    [
        "",
        ".",
        "..",
        "CON",
        "con",
        "nul.txt",
        "NUL .txt",
        "Aux",
        "PRN.log",
        "COM1",
        "com9.dat",
        "LPT1",
        "COM¹",
        "trailing.",
        "trailing ",
        "a/b",
        "a\\b",
        "a:b",
        "a<b",
        "a>b",
        'a"b',
        "a|b",
        "a?b",
        "a*b",
        "a\x00b",
        "a\x1fb",
    ],
)
def test_validate_component_rejects_invalid_or_reserved_names(name: str) -> None:
    with pytest.raises(UnsafePathError):
        validate_component(name)


# --------------------------------------------------------------------------- DataLayout

EXPECTED_DIRECTORIES = (
    "database",
    "servers",
    "backups",
    "runtimes",
    "modpacks",
    "cache",
    "logs",
)


def test_layout_exposes_expected_directories(tmp_path: Path) -> None:
    layout = DataLayout(tmp_path)

    assert [d.name for d in layout.directories] == list(EXPECTED_DIRECTORIES)
    assert layout.database_file == tmp_path / "database" / "minecontrol.db"


def test_layout_ensure_creates_all_directories_and_is_idempotent(tmp_path: Path) -> None:
    layout = DataLayout(tmp_path / "MineControl")

    layout.ensure()
    layout.ensure()

    for name in EXPECTED_DIRECTORIES:
        assert (tmp_path / "MineControl" / name).is_dir()


def test_layout_ensure_reports_unusable_root(tmp_path: Path) -> None:
    blocker = tmp_path / "not-a-directory"
    blocker.write_text("occupied", encoding="utf-8")

    with pytest.raises(DataDirectoryError, match="not-a-directory"):
        DataLayout(blocker).ensure()


def test_server_dir_is_confined_to_servers_directory(tmp_path: Path) -> None:
    layout = DataLayout(tmp_path)

    assert layout.server_dir("3f2a9c") == (tmp_path / "servers" / "3f2a9c").resolve()
    with pytest.raises(UnsafePathError):
        layout.server_dir("../database")
