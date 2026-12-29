"""Exporting a server with its backups and history (ADR 0035)."""

import threading
import zipfile
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.db.models import BackupKind, PlayerStatSnapshot, Server
from minecontrol.services.backup_live import ConsoleSaver
from minecontrol.services.backups import BackupManager
from minecontrol.services.errors import ConflictError
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.processes import ProcessState
from minecontrol.services.server_export import ExportJob, ExportPhase, ServerExporter
from minecontrol.services.server_package import read_package
from minecontrol.services.servers import MAX_MOTD_LENGTH


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


def _app(world: World) -> Any:
    return world.client.app


def _exporter(world: World) -> ServerExporter:
    exporter: ServerExporter = _app(world).state.exporter
    return exporter


def _server(world: World, server_id: str) -> Server:
    with world.setup.database.session() as session:
        server = session.get(Server, server_id)
        assert server is not None
        session.expunge(server)
        return server


def _status(world: World, server_id: str) -> ServerStatus:
    info = world.manager.info(server_id)
    return ServerStatus.STOPPED if info is None else ServerStatus.RUNNING


def _export(world: World, server_id: str, exporter: ServerExporter | None = None) -> ExportJob:
    exporter = exporter or _exporter(world)
    exporter.start(
        _server(world, server_id),
        status=lambda: _status(world, server_id),
        saver=ConsoleSaver(world.manager),
    )
    until(lambda: exporter.job(server_id).finished, timeout=90)  # type: ignore[union-attr]
    job = exporter.job(server_id)
    assert job is not None
    return job


def _backup(world: World, server_id: str) -> None:
    backups: BackupManager = _app(world).state.backups
    backups.start(
        _server(world, server_id),
        BackupKind.MANUAL,
        "à la main",
        status=lambda: _status(world, server_id),
        saver=ConsoleSaver(world.manager),
    )
    # a minigames server holds thousands of small files
    until(lambda: backups.job(server_id).finished, timeout=150)  # type: ignore[union-attr]


def test_export_stopped_server(world: World) -> None:
    server_id = world.server()
    (world.folder(server_id) / "world").mkdir(exist_ok=True)
    (world.folder(server_id) / "world" / "level.dat").write_bytes(b"level")

    job = _export(world, server_id)

    assert job.phase is ExportPhase.DONE, job.error_code
    assert job.file_name is not None and job.file_name.startswith("Survie-")
    opened = read_package(_exporter(world).file(server_id))
    manifest = opened.manifest
    [current] = [b for b in manifest.backups if b.id == manifest.current_backup]
    assert current.kind is BackupKind.MANUAL
    assert current.label is not None and current.label.startswith("Export du ")
    listing = world.client.get(f"/api/v1/servers/{server_id}/backups").json()
    assert current.id in [item["id"] for item in listing["items"]]
    server = _server(world, server_id)
    assert manifest.settings.port == server.port
    assert manifest.settings.name == "Survie"
    assert opened.modpack is None


def test_export_keeps_the_longest_message(world: World) -> None:
    server_id = world.server()
    motd = ("&d✿&f" * 60)[:MAX_MOTD_LENGTH]  # colour codes make it long, not wide
    response = world.client.patch(f"/api/v1/servers/{server_id}", json={"motd": motd})
    assert response.status_code == 200, response.text

    job = _export(world, server_id)

    assert job.phase is ExportPhase.DONE, job.error_code
    assert read_package(_exporter(world).file(server_id)).manifest.settings.motd == motd


def test_export_keeps_every_backup_and_stats(world: World) -> None:
    server_id = world.server()
    _backup(world, server_id)
    _backup(world, server_id)
    with world.setup.database.session() as session:
        session.add(
            PlayerStatSnapshot(
                server_id=server_id,
                uuid="0" * 8 + "-0000-0000-0000-" + "0" * 12,
                taken_at=datetime(2026, 12, 1, tzinfo=UTC),
                data=b"\x78\x9c\x03\x00\x00\x00\x00\x01",
            )
        )
        session.commit()

    job = _export(world, server_id)

    assert job.phase is ExportPhase.DONE, job.error_code
    opened = read_package(_exporter(world).file(server_id))
    assert len(opened.manifest.backups) == 3
    assert opened.stats == [
        {
            "uuid": "00000000-0000-0000-0000-000000000000",
            "taken_at": "2026-12-01T00:00:00+00:00",
            "data": "eJwDAAAAAAE=",
        }
    ]
    assert opened.catalog == {"plugins": [], "datapacks": [], "modpack": None}


def test_export_running_server(world: World) -> None:
    server_id = world.server()
    assert world.client.post(f"/api/v1/servers/{server_id}/start").status_code == 200
    until(lambda: (info := world.manager.info(server_id)) and info.state is ProcessState.RUNNING)

    job = _export(world, server_id)

    assert job.phase is ExportPhase.DONE, job.error_code
    manifest = read_package(_exporter(world).file(server_id)).manifest
    [current] = [b for b in manifest.backups if b.id == manifest.current_backup]
    assert current.running is True


def test_one_export_at_a_time(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    server_id = world.server()
    exporter = _exporter(world)
    release = threading.Event()
    original = exporter._pack

    def slow(*args: Any, **kwargs: Any) -> Any:
        release.wait(10)
        return original(*args, **kwargs)

    monkeypatch.setattr(exporter, "_pack", slow)
    exporter.start(
        _server(world, server_id),
        status=lambda: _status(world, server_id),
        saver=ConsoleSaver(world.manager),
    )
    try:
        with pytest.raises(ConflictError) as error:
            exporter.start(
                _server(world, server_id),
                status=lambda: _status(world, server_id),
                saver=ConsoleSaver(world.manager),
            )
        assert error.value.code == "export_running"
        with pytest.raises(ConflictError) as not_ready:
            exporter.file(server_id)
        assert not_ready.value.code == "export_not_ready"
    finally:
        release.set()
    until(lambda: exporter.job(server_id).finished, timeout=20)  # type: ignore[union-attr]


def test_cleanup_removes_old_files(world: World) -> None:
    server_id = world.server()
    now = [datetime(2026, 12, 10, 12, tzinfo=UTC)]
    app = _app(world)
    exporter = ServerExporter(
        world.setup.database, app.state.layout, app.state.backups, clock=lambda: now[0]
    )
    try:
        job = _export(world, server_id, exporter)
        assert job.phase is ExportPhase.DONE, job.error_code
        path = exporter.file(server_id)
        assert path.is_file()

        now[0] += timedelta(hours=25)
        exporter.cleanup()

        assert not path.exists()
        with pytest.raises(ConflictError) as error:
            exporter.file(server_id)
        assert error.value.code == "export_not_ready"
    finally:
        exporter.shutdown()


def test_leftovers_are_removed_at_startup(world: World) -> None:
    app = _app(world)
    exports = app.state.layout.exports_dir
    exports.mkdir(parents=True, exist_ok=True)
    (exports / "old.minecontrol.zip").write_bytes(b"x")
    exporter = ServerExporter(world.setup.database, app.state.layout, app.state.backups)

    exporter.cleanup()

    assert list(exports.iterdir()) == []
    exporter.shutdown()


def test_shared_map_excludes_history_settings_and_plugins(world: World) -> None:
    sid = world.server()
    folder = world.folder(sid)
    config = folder / "server.properties"
    with config.open("a", encoding="ascii") as output:
        output.write("level-name=Ile\nmanagement-server-secret=dummy\n")
    for filename in [
        "Ile/level.dat",
        "Ile/region/r.-1.0.mca",
        "Ile/playerdata/U.dat",
        "Ile/datapacks/hidden.zip",
        "plugins/private.yml",
        "ops.json",
    ]:
        path = folder / filename
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(b"test")
    url = f"/api/v1/servers/{sid}/export"
    assert world.client.post(url + "?world_only=true").status_code == 202
    exporter = _exporter(world)
    until(lambda: (job := exporter.job(sid)) and job.finished)
    assert world.client.get(url + "/file").status_code == 409
    assert world.client.get(url + "/file?world_only=true").status_code == 200
    with zipfile.ZipFile(exporter.file(sid, world_only=True)) as archive:
        assert sorted(archive.namelist()) == ["Ile/level.dat", "Ile/region/r.-1.0.mca"]
    [item] = world.client.get(f"/api/v1/servers/{sid}/backups").json()["items"]
    with zipfile.ZipFile(exporter.layout.backups_dir / sid / (item["id"] + ".zip")) as backup:
        assert b"management-server-secret" not in backup.read("server.properties")
        assert b"level-name=Ile" in backup.read("server.properties")
    assert "management-server-secret" in config.read_text("ascii")


def test_export_never_picks_up_a_different_backup(world: World) -> None:
    server_id = world.server()
    _backup(world, server_id)
    with pytest.raises(ConflictError) as error:
        _exporter(world)._wait_for_backup(server_id, "unrelated-job")
    assert error.value.code == "export_failed"
