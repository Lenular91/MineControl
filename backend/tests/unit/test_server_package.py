"""The .minecontrol.zip file that carries a server to another PC (ADR 0035)."""

import hashlib
import json
import threading
import zipfile
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from minecontrol.db.models import BackupKind, Difficulty, GameMode, JvmProfile, ServerSoftware
from minecontrol.services.errors import ServiceError
from minecontrol.services.server_package import (
    MANIFEST_NAME,
    PackageBackup,
    PackageManifest,
    PackageSettings,
    extract_backup,
    package_name,
    read_package,
    write_package,
)

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


def _archive(path: Path, content: bytes) -> tuple[Path, str]:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("world/level.dat", content)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def _settings() -> PackageSettings:
    return PackageSettings(
        name="Survie",
        software=ServerSoftware.PAPER,
        minecraft_version="1.21.4",
        software_build=200,
        loader_version=None,
        java_major=21,
        memory_min_mb=1024,
        memory_max_mb=2048,
        port=25565,
        max_players=20,
        gamemode=GameMode.SURVIVAL,
        difficulty=Difficulty.NORMAL,
        motd="Salut",
        jvm_profile=JvmProfile.OPTIMIZED,
        restart_on_crash=True,
        daily_restart_minute=240,
        backup_interval_hours=6,
        backup_keep=7,
    )


def _backup(backup_id: str, sha256: str, size: int) -> PackageBackup:
    return PackageBackup(
        id=backup_id,
        created_at=NOW,
        kind=BackupKind.MANUAL,
        label="Export du 10/12/2026",
        minecraft_version="1.21.4",
        size_bytes=size,
        file_count=1,
        sha256=sha256,
        running=False,
    )


def _package(tmp_path: Path) -> tuple[Path, PackageManifest, dict[str, Path]]:
    first, first_sha = _archive(tmp_path / "a.zip", b"first world")
    second, second_sha = _archive(tmp_path / "b.zip", b"second world")
    manifest = PackageManifest(
        format=1,
        app_version="0.1.0",
        exported_at=NOW,
        settings=_settings(),
        backups=[
            _backup("a" * 32, first_sha, first.stat().st_size),
            _backup("b" * 32, second_sha, second.stat().st_size),
        ],
        current_backup="a" * 32,
    )
    archives = {"a" * 32: first, "b" * 32: second}
    target = tmp_path / "out" / "Survie.minecontrol.zip"
    target.parent.mkdir()
    write_package(
        target,
        manifest,
        archives,
        [{"uuid": "u", "taken_at": NOW.isoformat(), "data": "eJw="}],
        {"plugins": [{"project_id": "p"}], "datapacks": [], "modpack": None},
        progress=lambda done: None,
    )
    return target, manifest, archives


def _rewrite(source: Path, target: Path, change: Any) -> None:
    """Copy ``source`` into ``target``, letting ``change`` edit the entries."""
    with zipfile.ZipFile(source) as old:
        entries = {info.filename: old.read(info) for info in old.infolist()}
    change(entries)
    with zipfile.ZipFile(target, "w") as new:
        for name, data in entries.items():
            new.writestr(name, data)


def _code(error: pytest.ExceptionInfo[ServiceError]) -> str:
    return error.value.code


def test_round_trip(tmp_path: Path) -> None:
    target, manifest, archives = _package(tmp_path)

    opened = read_package(target)

    assert opened.manifest == manifest
    assert opened.stats == [{"uuid": "u", "taken_at": NOW.isoformat(), "data": "eJw="}]
    assert opened.catalog == {"plugins": [{"project_id": "p"}], "datapacks": [], "modpack": None}
    for info in manifest.backups:
        copy = tmp_path / f"copy-{info.id}.zip"
        extract_backup(target, opened.backups[info.id], copy, info.sha256, cancel=threading.Event())
        assert copy.read_bytes() == archives[info.id].read_bytes()
    assert not list(target.parent.glob("*.partial"))


def test_archives_are_stored(tmp_path: Path) -> None:
    target, _, _ = _package(tmp_path)

    with zipfile.ZipFile(target) as package:
        stored = [
            info.compress_type
            for info in package.infolist()
            if info.filename.startswith("backups/")
        ]

    assert stored == [zipfile.ZIP_STORED, zipfile.ZIP_STORED]


def test_unknown_format_refused(tmp_path: Path) -> None:
    target, _, _ = _package(tmp_path)
    newer = tmp_path / "newer.zip"

    def bump(entries: dict[str, bytes]) -> None:
        manifest = json.loads(entries[MANIFEST_NAME])
        manifest["format"] = 2
        entries[MANIFEST_NAME] = json.dumps(manifest).encode()

    _rewrite(target, newer, bump)

    with pytest.raises(ServiceError) as error:
        read_package(newer)
    assert _code(error) == "export_file_too_new"


@pytest.mark.parametrize("name", ["../x", "C:/x", "/x", "backups/../a.zip", "autre.txt"])
def test_unexpected_entry_refused(tmp_path: Path, name: str) -> None:
    target, _, _ = _package(tmp_path)
    trapped = tmp_path / "trapped.zip"
    _rewrite(target, trapped, lambda entries: entries.__setitem__(name, b"x"))

    with pytest.raises(ServiceError) as error:
        read_package(trapped)
    assert _code(error) == "export_file_invalid"


def test_missing_current_backup_refused(tmp_path: Path) -> None:
    target, _, _ = _package(tmp_path)
    missing = tmp_path / "missing.zip"
    _rewrite(target, missing, lambda entries: entries.pop(f"backups/{'a' * 32}.zip"))

    with pytest.raises(ServiceError) as error:
        read_package(missing)
    assert _code(error) == "export_file_invalid"


def test_not_a_zip_refused(tmp_path: Path) -> None:
    bogus = tmp_path / "bogus.minecontrol.zip"
    bogus.write_bytes(b"not a zip at all")

    with pytest.raises(ServiceError) as error:
        read_package(bogus)
    assert _code(error) == "export_file_invalid"


def test_corrupted_backup_detected(tmp_path: Path) -> None:
    target, manifest, _ = _package(tmp_path)
    opened = read_package(target)
    copy = tmp_path / "copy.zip"

    with pytest.raises(ServiceError) as error:
        extract_backup(
            target,
            opened.backups[manifest.current_backup],
            copy,
            "0" * 64,
            cancel=threading.Event(),
        )

    assert _code(error) == "backup_corrupted"
    assert not copy.exists()
    assert not list(tmp_path.glob("copy.zip*"))


def test_package_name() -> None:
    assert (
        package_name("Survie: été/2", date(2026, 12, 10))
        == "Survie- été-2-2026-12-10.minecontrol.zip"
    )


def test_modpack_travels_with_the_server(tmp_path: Path) -> None:
    target, manifest, archives = _package(tmp_path)
    pack = tmp_path / "pack.mrpack"
    pack.write_bytes(b"the pack")
    with_pack = tmp_path / "out" / "pack.minecontrol.zip"
    write_package(with_pack, manifest, archives, [], {}, modpack=pack, progress=lambda done: None)

    assert read_package(target).modpack is None
    opened = read_package(with_pack)
    assert opened.modpack is not None
    copy = tmp_path / "copy.mrpack"
    extract_backup(with_pack, opened.modpack, copy, None, cancel=threading.Event())
    assert copy.read_bytes() == b"the pack"
