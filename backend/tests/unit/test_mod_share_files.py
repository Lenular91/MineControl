"""The players' .mrpack and .zip (services/mod_share.py, ADR 0037)."""

import json
import threading
import time
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from minecontrol.core.paths import DataLayout
from minecontrol.db.models import ServerSoftware
from minecontrol.services import modpacks
from minecontrol.services.errors import ConflictError, RuleViolationError, UnavailableError
from minecontrol.services.mod_share import (
    ModSharer,
    ShareFormat,
    ShareItem,
    ShareJob,
    SharePhase,
    ShareView,
    readme_text,
    share_view,
)
from minecontrol.services.remote import RemoteJson
from support.mod_share import Modrinth, _players_pack, write_jar
from support.mod_share import modrinth as modrinth
from support.mod_share import remote as remote

SERVER_ID = "a" * 32


def _view(server_dir: Path, remote: RemoteJson, pack: Path | None = None) -> ShareView:
    return share_view(
        server_dir,
        ServerSoftware.FABRIC,
        minecraft="1.21.4",
        loader_version="0.16.10",
        remote=remote,
        pack=pack,
    )


def _no_download(item: ShareItem, target: Path) -> None:
    raise AssertionError(f"unexpected download of {item.file_name}")


def _sharer(tmp_path: Path, download: Any = _no_download, **kwargs: Any) -> ModSharer:
    return ModSharer(DataLayout(tmp_path / "data"), download=download, **kwargs)


def _wait(sharer: ModSharer) -> ShareJob:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        job = sharer.job(SERVER_ID)
        if job is not None and job.finished:
            return job
        time.sleep(0.02)
    raise AssertionError("the share did not finish")


@pytest.fixture
def server(tmp_path: Path, modrinth: Modrinth) -> Path:
    mods = tmp_path / "server" / "mods"
    modrinth.add(write_jar(mods, "jei.jar", "jei"), "u6dRKJwZ", "JEI", "required", "required")
    modrinth.add(
        write_jar(mods, "lithium.jar", "lith"), "gvQqBUqZ", "Lithium", "unsupported", "required"
    )
    modrinth.add(write_jar(mods, "map.jar", "map"), "Map00001", "Map", "optional", "optional")
    write_jar(mods, "mine.jar", "mine", name="My Mod")
    return tmp_path / "server"


def test_mrpack_reads_back(tmp_path: Path, server: Path, remote: RemoteJson) -> None:
    sharer = _sharer(tmp_path)
    sharer.start(
        SERVER_ID, "Mon serveur", server, _view(server, remote), ShareFormat.MRPACK, {"map.jar"}
    )

    job = _wait(sharer)

    assert job.phase is SharePhase.DONE, job.error_message
    assert job.file_name == "Mon serveur-mods.mrpack"
    path = sharer.file(SERVER_ID)
    modpacks.read_modpack(path)  # MineControl would import it
    with zipfile.ZipFile(path) as archive:
        index = json.loads(archive.read(modpacks.INDEX_FILE))
        names = archive.namelist()
    assert [file["path"] for file in index["files"]] == ["mods/jei.jar"]
    assert index["files"][0]["env"] == {"client": "required", "server": "unsupported"}
    assert index["dependencies"] == {"minecraft": "1.21.4", "fabric-loader": "0.16.10"}
    assert index["name"] == "Mon serveur — mods des joueurs"
    assert "overrides/mods/mine.jar" in names
    assert not [name for name in names if "lithium" in name or "map" in name]


def test_zip_holds_jars_and_readme(tmp_path: Path, server: Path, remote: RemoteJson) -> None:
    sharer = _sharer(tmp_path)
    sharer.start(SERVER_ID, "Srv", server, _view(server, remote), ShareFormat.ZIP, set())

    job = _wait(sharer)

    assert job.phase is SharePhase.DONE, job.error_message
    assert job.file_name == "Srv-mods.zip"
    with zipfile.ZipFile(sharer.file(SERVER_ID)) as archive:
        assert archive.read("mods/jei.jar") == (server / "mods" / "jei.jar").read_bytes()
        assert sorted(n for n in archive.namelist() if n.startswith("mods/")) == [
            "mods/jei.jar",
            "mods/map.jar",
            "mods/mine.jar",
        ]
        readme = archive.read("LISEZMOI.txt").decode("utf-8")
    assert "https://fabricmc.net/use/installer/" in readme
    assert job.done_bytes == job.total_bytes > 0


def test_readme_names_the_loader() -> None:
    view = ShareView("1.21.1", ServerSoftware.NEOFORGE, "21.1.77", True, [], 0)

    text = readme_text(view)

    assert "NeoForge 21.1.77" in text
    assert "Minecraft 1.21.1" in text
    assert "https://neoforged.net/" in text
    assert "%APPDATA%\\.minecraft" in text


def test_zip_downloads_pack_files(tmp_path: Path, remote: RemoteJson) -> None:
    server = tmp_path / "server"
    write_jar(server / "mods", "shared.jar", "shared")
    downloaded: list[str] = []

    def download(item: ShareItem, target: Path) -> None:
        downloaded.append(item.file_name)
        target.write_bytes(b"jar of " + item.file_name.encode())

    sharer = _sharer(tmp_path, download)
    view = _view(server, remote, _players_pack(tmp_path))
    sharer.start(SERVER_ID, "Srv", server, view, ShareFormat.ZIP, set())

    job = _wait(sharer)

    assert job.phase is SharePhase.DONE, job.error_message
    assert sorted(downloaded) == ["minimap.jar", "zoom.jar"]
    with zipfile.ZipFile(sharer.file(SERVER_ID)) as archive:
        assert archive.read("mods/minimap.jar") == b"jar of minimap.jar"
        assert archive.read("config/a.toml") == b"1234"


def test_bad_download_leaves_nothing(tmp_path: Path, remote: RemoteJson) -> None:
    server = tmp_path / "server"
    write_jar(server / "mods", "shared.jar", "shared")

    def download(item: ShareItem, target: Path) -> None:
        target.write_bytes(b"half")
        raise UnavailableError("checksum_mismatch", "The downloaded file does not match.")

    sharer = _sharer(tmp_path, download)
    view = _view(server, remote, _players_pack(tmp_path))
    sharer.start(SERVER_ID, "Srv", server, view, ShareFormat.ZIP, set())

    job = _wait(sharer)

    assert (job.phase, job.error_code) == (SharePhase.FAILED, "checksum_mismatch")
    shares = DataLayout(tmp_path / "data").shares_dir
    assert not shares.exists() or not any(shares.iterdir())


def test_locked_mod_cannot_be_excluded(tmp_path: Path, server: Path, remote: RemoteJson) -> None:
    with pytest.raises(RuleViolationError) as caught:
        _sharer(tmp_path).start(
            SERVER_ID, "Srv", server, _view(server, remote), ShareFormat.ZIP, {"jei.jar"}
        )
    assert caught.value.code == "share_locked_mod"


def test_second_start_conflicts(tmp_path: Path, remote: RemoteJson) -> None:
    server = tmp_path / "server"
    write_jar(server / "mods", "shared.jar", "shared")
    release = threading.Event()

    def download(item: ShareItem, target: Path) -> None:
        release.wait(5)
        target.write_bytes(b"x")

    sharer = _sharer(tmp_path, download)
    view = _view(server, remote, _players_pack(tmp_path))
    sharer.start(SERVER_ID, "Srv", server, view, ShareFormat.ZIP, set())
    try:
        with pytest.raises(ConflictError) as caught:
            sharer.start(SERVER_ID, "Srv", server, view, ShareFormat.MRPACK, set())
        assert caught.value.code == "share_running"
    finally:
        release.set()
        _wait(sharer)
        sharer.shutdown()


def test_file_before_done(tmp_path: Path) -> None:
    with pytest.raises(ConflictError) as caught:
        _sharer(tmp_path).file(SERVER_ID)
    assert caught.value.code == "share_not_ready"


def test_cleanup_removes_old_files(tmp_path: Path, server: Path, remote: RemoteJson) -> None:
    now = [datetime(2026, 12, 10, 12, tzinfo=UTC)]
    sharer = _sharer(tmp_path, clock=lambda: now[0])
    sharer.start(SERVER_ID, "Srv", server, _view(server, remote), ShareFormat.MRPACK, set())
    _wait(sharer)
    stray = DataLayout(tmp_path / "data").shares_dir / "leftover.zip"
    stray.write_bytes(b"x")

    sharer.cleanup()
    assert not stray.exists()
    assert sharer.file(SERVER_ID).is_file()

    now[0] += timedelta(hours=25)
    sharer.cleanup()
    assert sharer.job(SERVER_ID) is None
    assert not any(DataLayout(tmp_path / "data").shares_dir.iterdir())
