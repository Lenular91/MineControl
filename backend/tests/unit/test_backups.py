import _winapi
import io
import json
import threading
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.db.models import Backup, InstallState, Server
from minecontrol.services.backup_archive import (
    MANIFEST,
    BackupCancelledError,
    SourceFile,
    check_free_space,
    source_files,
    write_archive,
)
from minecontrol.services.backup_live import _SAVED
from minecontrol.services.backups import BackupManager, _check_status
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.processes import ProcessState

# --------------------------------------------------------------------------- files


def _tree(root: Path, files: dict[str, bytes]) -> None:
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def test_what_is_saved(tmp_path: Path) -> None:
    server = tmp_path / "server"
    _tree(
        server,
        {
            "server.jar": b"jar",
            "server.properties": b"motd=x",
            "whitelist.json": b"[]",
            "world/level.dat": b"level",
            "world/session.lock": b"lock",
            "world/region/r.0.0.mca": b"region",
            "logs/latest.log": b"log",
            "cache/mojang_1.jar": b"cache",
            "libraries/lib.jar": b"lib",
            "versions/26.3/server.jar": b"v",
            "plugins/Example/versions/data.yml": b"kept: not at the top",
            "crash-reports/crash.txt": b"crash",
            "minecontrol-backup.json": b"{}",
            "world/old.partial": b"half",
        },
    )
    outside = tmp_path / "outside"
    _tree(outside, {"secret.txt": b"secret"})
    _winapi.CreateJunction(str(outside), str(server / "junction"))

    names = [file.name for file in source_files(server)]

    assert names == [
        "crash-reports/crash.txt",
        "plugins/Example/versions/data.yml",
        "server.properties",
        "whitelist.json",
        "world/level.dat",
        "world/region/r.0.0.mca",
    ]


def _archive(tmp_path: Path, files: list[SourceFile], **kwargs: Any) -> Path:
    target = tmp_path / "out" / "backup.zip"
    defaults: dict[str, Any] = {"cancel": threading.Event(), "progress": lambda done: None}
    write_archive(files, target, {"server_name": "Survie"}, **(defaults | kwargs))
    return target


def test_the_archive_holds_the_files_and_a_manifest(tmp_path: Path) -> None:
    server = tmp_path / "server"
    _tree(server, {"server.properties": b"motd=x\n" * 100, "world/region/r.0.0.mca": b"r" * 5000})
    seen: list[int] = []

    target = tmp_path / "out" / "backup.zip"
    result = write_archive(
        source_files(server),
        target,
        {"server_name": "Île"},
        cancel=threading.Event(),
        progress=seen.append,
    )

    with zipfile.ZipFile(target) as archive:
        assert archive.namelist() == [MANIFEST, "server.properties", "world/region/r.0.0.mca"]
        assert json.loads(archive.read(MANIFEST)) == {"format": 1, "server_name": "Île"}
        assert archive.read("world/region/r.0.0.mca") == b"r" * 5000
        assert archive.getinfo("world/region/r.0.0.mca").compress_type == zipfile.ZIP_STORED
        assert archive.getinfo("server.properties").compress_type == zipfile.ZIP_DEFLATED
    assert result.file_count == 2 and result.size_bytes == target.stat().st_size
    assert len(result.sha256) == 64
    assert seen[-1] == 700 + 5000
    assert not (tmp_path / "out" / "backup.zip.partial").exists()


def test_a_cancelled_archive_leaves_nothing(tmp_path: Path) -> None:
    server = tmp_path / "server"
    _tree(server, {"a.txt": b"a"})
    cancel = threading.Event()
    cancel.set()

    with pytest.raises(BackupCancelledError):
        _archive(tmp_path, source_files(server), cancel=cancel)

    assert list((tmp_path / "out").iterdir()) == []


def test_a_file_gone_meanwhile_fails_the_backup(tmp_path: Path) -> None:
    missing = SourceFile(tmp_path / "gone.dat", "gone.dat", 3, 0.0)

    with pytest.raises(ConflictError) as caught:
        _archive(tmp_path, [missing])

    assert caught.value.code == "server_files_changed"
    assert list((tmp_path / "out").iterdir()) == []


def test_free_space_is_checked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "minecontrol.services.backup_archive.shutil.disk_usage",
        lambda path: type("Usage", (), {"free": 150 * 2**20})(),
    )

    check_free_space(tmp_path, 10 * 2**20)
    with pytest.raises(RuleViolationError) as caught:
        check_free_space(tmp_path, 60 * 2**20)
    assert caught.value.code == "insufficient_disk_space"


# --------------------------------------------------------------------------- API


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


def _manager(world: World) -> BackupManager:
    app: Any = world.client.app
    backups: BackupManager = app.state.backups
    return backups


def _url(server_id: str, suffix: str = "") -> str:
    return f"/api/v1/servers/{server_id}/backups{suffix}"


def _backup(world: World, server_id: str, **body: Any) -> dict[str, Any]:
    response = world.client.post(_url(server_id), json=body)
    assert response.status_code == 202, response.text
    until(lambda: _manager(world).job(server_id).finished)  # type: ignore[union-attr]
    listing: dict[str, Any] = world.client.get(_url(server_id)).json()
    return listing


def _events(world: World, server_id: str) -> list[str]:
    response = world.client.get("/api/v1/events", params={"server_id": server_id})
    return [event["message"] for event in response.json()["items"]]


def test_back_up_a_stopped_server(world: World) -> None:
    server_id = world.server()
    _tree(world.folder(server_id), {"world/level.dat": b"level", "logs/latest.log": b"log"})

    listing = _backup(world, server_id, label="  Avant la mise à jour ")

    [item] = listing["items"]
    assert listing["job"]["phase"] == "done" and listing["job"]["backup_id"] == item["id"]
    assert item["kind"] == "manual" and item["label"] == "Avant la mise à jour"
    assert item["minecraft_version"] == "26.3" and not item["running"]
    assert listing["total_bytes"] == item["size_bytes"] > 0
    archive = _manager(world).layout.backups_dir / server_id / f"{item['id']}.zip"
    with zipfile.ZipFile(archive) as content:
        names = content.namelist()
        manifest = json.loads(content.read(MANIFEST))
    assert "world/level.dat" in names and "server.properties" in names
    assert "server.jar" not in names and "logs/latest.log" not in names
    assert manifest["server_name"] == "Survie" and manifest["kind"] == "manual"
    assert item["file_count"] == len(names) - 1
    assert any(
        message.startswith("Sauvegarde de « Survie » créée")
        for message in _events(world, server_id)
    )


def test_download(world: World) -> None:
    server_id = world.server()
    [item] = _backup(world, server_id)["items"]

    response = world.client.get(_url(server_id, f"/{item['id']}/download"))

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert 'filename="Survie-' in response.headers["content-disposition"]
    assert zipfile.ZipFile(io.BytesIO(response.content)).testzip() is None


def test_delete_is_confirmed_by_the_id(world: World) -> None:
    server_id = world.server()
    [item] = _backup(world, server_id)["items"]
    archive = _manager(world).layout.backups_dir / server_id / f"{item['id']}.zip"

    wrong = world.client.delete(_url(server_id, f"/{item['id']}"), params={"confirm": "oui"})
    right = world.client.delete(_url(server_id, f"/{item['id']}"), params={"confirm": item["id"]})

    assert wrong.status_code == 422 and wrong.json()["error"]["code"] == "confirmation_mismatch"
    assert right.status_code == 204
    assert not archive.exists() and world.client.get(_url(server_id)).json()["items"] == []
    missing = world.client.get(_url(server_id, f"/{item['id']}/download"))
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "backup_not_found"


def _running(world: World, mode: str = "") -> str:
    server_id = world.server(mode=mode)
    assert world.client.post(f"/api/v1/servers/{server_id}/start").status_code == 200
    until(lambda: (info := world.manager.info(server_id)) and info.state is ProcessState.RUNNING)
    return server_id


def test_back_up_a_running_server(world: World) -> None:
    server_id = _running(world)
    saving = world.folder(server_id) / "saving.txt"

    listing = _backup(world, server_id)

    [item] = listing["items"]
    assert item["running"]
    archive = _manager(world).layout.backups_dir / server_id / f"{item['id']}.zip"
    with zipfile.ZipFile(archive) as content:
        assert content.read("world/level.dat") == b"saved"  # written by save-all
        assert content.read("saving.txt") == b"save-off"  # copied while paused
        assert json.loads(content.read(MANIFEST))["running"] is True
    until(lambda: saving.read_text(encoding="utf-8") == "save-on")
    output = world.manager.output(server_id)
    assert [line for line in output if line.startswith("> save")] == [
        "> save-off",
        "> save-all flush",
        "> save-on",
    ]
    assert any("serveur en marche" in message for message in _events(world, server_id))


def test_saves_are_back_on_when_the_save_is_not_confirmed(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("minecontrol.services.backup_live.SAVE_TIMEOUT", 0.5)
    server_id = _running(world, mode="ignore-save")

    listing = _backup(world, server_id)

    assert listing["items"] == []
    assert listing["job"]["error_code"] == "save_not_confirmed"
    until(lambda: (world.folder(server_id) / "saving.txt").read_text(encoding="utf-8") == "save-on")
    assert not (_manager(world).layout.backups_dir / server_id).exists()  # nothing copied


def test_a_server_stopped_during_the_copy_fails_the_backup(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id = _running(world)
    release = threading.Event()

    def slow(*args: Any, **kwargs: Any) -> Any:
        release.wait(10)
        return write_archive(*args, **kwargs)

    monkeypatch.setattr("minecontrol.services.backups.write_archive", slow)
    assert world.client.post(_url(server_id), json={}).status_code == 202
    until(lambda: _manager(world).job(server_id).phase == "archiving")  # type: ignore[union-attr]

    stopped = world.client.post(f"/api/v1/servers/{server_id}/stop")  # never blocked
    until(lambda: world.manager.info(server_id) is None)
    release.set()
    until(lambda: _manager(world).job(server_id).finished)  # type: ignore[union-attr]

    listing = world.client.get(_url(server_id)).json()
    assert stopped.status_code == 200
    assert listing["items"] == [] and listing["job"]["error_code"] == "server_stopped"
    assert list((_manager(world).layout.backups_dir / server_id).iterdir()) == []


def test_not_while_starting(world: World) -> None:
    server_id = world.server(mode="slow")
    world.client.post(f"/api/v1/servers/{server_id}/start")

    response = world.client.post(_url(server_id), json={})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "server_not_running"


@pytest.mark.parametrize(
    ("status", "result"),
    [
        (ServerStatus.STOPPED, False),
        (ServerStatus.RUNNING, True),
        (ServerStatus.STARTING, "server_not_running"),
        (ServerStatus.STOPPING, "server_stopping"),
        (ServerStatus.ORPHANED, "console_unavailable"),
    ],
)
def test_which_servers_can_be_backed_up(status: ServerStatus, result: bool | str) -> None:
    if isinstance(result, bool):
        assert _check_status(status) is result
        return
    with pytest.raises(ConflictError) as caught:
        _check_status(status)
    assert caught.value.code == result


@pytest.mark.parametrize(
    ("line", "saved"),
    [
        ("[12:00:00] [Server thread/INFO]: Saved the game", True),
        ("[Server thread/INFO]: Saved the world", True),
        ("[12:00:00 INFO]: Save complete.", True),
        ("[12:00:00] [Server thread/INFO]: <Steve> Saved the game", False),  # chat
        ("[12:00:00] [Server thread/INFO]: Saving the game (this may take a moment!)", False),
    ],
)
def test_only_the_server_confirms_a_save(line: str, saved: bool) -> None:
    assert bool(_SAVED.match(line)) is saved


def test_not_before_it_is_installed(world: World) -> None:
    server_id = world.server()
    with world.setup.database.session() as session:
        server = session.get(Server, server_id)
        assert server is not None
        server.install_state = InstallState.FAILED
        session.commit()

    response = world.client.post(_url(server_id), json={})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "server_not_installed"


def test_a_label_fits_on_one_line(world: World) -> None:
    server_id = world.server()

    response = world.client.post(_url(server_id), json={"label": "un\ndeux"})

    assert response.status_code == 422


def test_nothing_else_happens_to_the_server_during_a_backup(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id = world.server()
    release = threading.Event()
    real = write_archive

    def slow(*args: Any, **kwargs: Any) -> Any:
        release.wait(10)
        return real(*args, **kwargs)

    monkeypatch.setattr("minecontrol.services.backups.write_archive", slow)
    assert world.client.post(_url(server_id), json={}).status_code == 202
    base = f"/api/v1/servers/{server_id}"

    attempts = [
        world.client.post(_url(server_id), json={}),
        world.client.post(f"{base}/start"),
        world.client.patch(base, json={"motd": "Autre"}),
        world.client.delete(base, params={"confirm": "Survie"}),
    ]
    running = world.client.get(_url(server_id)).json()["job"]
    release.set()
    until(lambda: _manager(world).job(server_id).finished)  # type: ignore[union-attr]

    assert [response.status_code for response in attempts] == [409] * 4
    assert {response.json()["error"]["code"] for response in attempts} == {"backup_running"}
    assert running["phase"] in ("queued", "archiving")
    assert world.client.post(f"{base}/start").status_code == 200  # free again


def test_a_failed_backup_is_reported(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    server_id = world.server()

    def full(*args: Any, **kwargs: Any) -> Any:
        raise RuleViolationError("insufficient_disk_space", "Not enough free disk space.")

    monkeypatch.setattr("minecontrol.services.backups.check_free_space", full)

    listing = _backup(world, server_id)

    assert listing["items"] == []
    assert listing["job"]["phase"] == "failed"
    assert listing["job"]["error_code"] == "insufficient_disk_space"
    assert "Échec de la sauvegarde de « Survie »" in _events(world, server_id)


def test_deleting_the_server_deletes_its_backups(world: World) -> None:
    server_id = world.server()
    _backup(world, server_id)
    folder = _manager(world).layout.backups_dir / server_id

    response = world.client.delete(f"/api/v1/servers/{server_id}", params={"confirm": "Survie"})

    assert response.status_code == 204 and not folder.exists()
    with world.setup.database.session() as session:
        assert list(session.scalars(select(Backup))) == []


def test_cut_archives_are_removed_at_startup(world: World) -> None:
    leftover = _manager(world).layout.backups_dir / ("a" * 32) / "b.zip.partial"
    leftover.parent.mkdir(parents=True)
    leftover.write_bytes(b"half")

    _manager(world).cleanup()

    assert not leftover.exists()


def test_unknown_server_and_backup(world: World) -> None:
    server_id = world.server()

    assert world.client.get(_url("0" * 32)).status_code == 404
    assert (
        world.client.delete(_url(server_id, "/" + "1" * 32), params={"confirm": "x"}).status_code
        == 404
    )
    assert world.client.get(_url(server_id, "/not-an-id/download")).status_code == 422
