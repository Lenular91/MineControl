"""Importing a server exported by MineControl (ADR 0035)."""

import json
import shutil
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_processes import World, until
from test_server_create_api import VANILLA_URL, Setup
from test_server_export import _backup, _export
from test_server_package import _rewrite

from minecontrol.db.models import (
    Backup,
    ModpackOrigin,
    PlayerStatSnapshot,
    Server,
    ServerModpack,
)
from minecontrol.services.modpack_installs import kept_pack
from minecontrol.services.server_export import ExportPhase, ServerExporter
from minecontrol.services.server_import import ImportJob, ImportPhase, ServerImporter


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


def _importer(world: World) -> ServerImporter:
    importer: ServerImporter = _app(world).state.importer
    return importer


def _package(world: World, server_id: str, tmp_path: Path, name: str = "copy") -> Path:
    """Export the server, and keep a copy of its file (an import consumes it)."""
    job = _export(world, server_id)
    assert job.phase is ExportPhase.DONE, job.error_code
    exporter: ServerExporter = _app(world).state.exporter
    copy = tmp_path / f"{name}.minecontrol.zip"
    shutil.copyfile(exporter.file(server_id), copy)
    return copy


def _delete(world: World, server_id: str) -> None:
    response = world.client.delete(f"/api/v1/servers/{server_id}", params={"confirm": "Survie"})
    assert response.status_code == 204, response.text


def _import(world: World, package: Path, importer: ServerImporter | None = None) -> ImportJob:
    importer = importer or _importer(world)
    job = importer.start(package)
    until(lambda: importer.job(job.job_id).finished, timeout=30)
    return importer.job(job.job_id)


def _servers(world: World) -> list[Server]:
    with world.setup.database.session() as session:
        servers = list(session.scalars(select(Server).order_by(Server.created_at)))
        for server in servers:
            session.expunge(server)
        return servers


def _backups(world: World, server_id: str) -> list[Backup]:
    with world.setup.database.session() as session:
        return list(
            session.scalars(
                select(Backup).where(Backup.server_id == server_id).order_by(Backup.created_at)
            )
        )


def test_import_recreates_the_server(world: World, tmp_path: Path) -> None:
    server_id = world.server(max_players=7, motd="Bienvenue", port=25600)
    folder = world.folder(server_id)
    (folder / "world").mkdir(exist_ok=True)
    (folder / "world" / "level.dat").write_bytes(b"my world")
    with world.setup.database.session() as session:
        session.add(
            PlayerStatSnapshot(
                server_id=server_id,
                uuid="00000000-0000-0000-0000-000000000000",
                taken_at=datetime(2026, 12, 1, tzinfo=UTC),
                data=b"\x78\x9c\x03\x00\x00\x00\x00\x01",
            )
        )
        session.commit()
    _backup(world, server_id)
    _backup(world, server_id)
    package = _package(world, server_id, tmp_path)
    labels = sorted(str(backup.label) for backup in _backups(world, server_id))
    _delete(world, server_id)

    job = _import(world, package)

    assert job.phase is ImportPhase.DONE, (job.error_code, job.error_message)
    assert job.adjustments == []
    [server] = _servers(world)
    assert server.id == job.server_id and server.id != server_id
    assert (server.name, server.port, server.max_players, server.motd) == (
        "Survie",
        25600,
        7,
        "Bienvenue",
    )
    assert server.eula_accepted_at is None and server.open_to_friends is False
    assert server.start_with_app is False
    new_folder = world.folder(server.id)
    assert (new_folder / "world" / "level.dat").read_bytes() == b"my world"
    assert (new_folder / "server.jar").is_file()
    assert not (new_folder / "eula.txt").exists()
    assert "server-port=25600" in (new_folder / "server.properties").read_text("utf-8")
    assert sorted(str(backup.label) for backup in _backups(world, server.id)) == labels
    for backup in _backups(world, server.id):
        archive = _app(world).state.backups.archive(backup)
        assert archive.is_file()
    with world.setup.database.session() as session:
        snapshots = list(
            session.scalars(
                select(PlayerStatSnapshot).where(PlayerStatSnapshot.server_id == server.id)
            )
        )
    assert [snapshot.data for snapshot in snapshots] == [b"\x78\x9c\x03\x00\x00\x00\x00\x01"]
    assert not package.exists()
    events = world.client.get("/api/v1/events", params={"server_id": server.id}).json()
    assert "server.imported" in [event["kind"] for event in events["items"]]


def test_import_twice_adjusts_name_and_port(world: World, tmp_path: Path) -> None:
    server_id = world.server(port=25600)
    package = _package(world, server_id, tmp_path)
    old_ids = {backup.id for backup in _backups(world, server_id)}

    job = _import(world, package)

    assert job.phase is ImportPhase.DONE, (job.error_code, job.error_message)
    copy = next(server for server in _servers(world) if server.id == job.server_id)
    assert copy.name == "Survie (2)" and copy.port == 25601
    assert [(a.field, a.before, a.after) for a in job.adjustments] == [
        ("name", "Survie", "Survie (2)"),
        ("port", "25600", "25601"),
    ]
    properties = (world.folder(copy.id) / "server.properties").read_text("utf-8")
    assert "server-port=25601" in properties
    assert not old_ids & {backup.id for backup in _backups(world, copy.id)}


def test_memory_lowered(world: World, tmp_path: Path) -> None:
    server_id = world.server(memory_min_mb=3072, memory_max_mb=4096)
    package = _package(world, server_id, tmp_path)
    _delete(world, server_id)
    app = _app(world)
    importer = ServerImporter(
        world.setup.database,
        app.state.layout,
        app.state.importer.creation,
        app.state.server_installer,
        system_memory_mb=2048,
    )
    try:
        job = _import(world, package, importer)
    finally:
        importer.shutdown()

    assert job.phase is ImportPhase.DONE, (job.error_code, job.error_message)
    [server] = _servers(world)
    assert (server.memory_min_mb, server.memory_max_mb) == (2048, 2048)
    assert [(a.field, a.before, a.after) for a in job.adjustments] == [("memory", "4096", "2048")]


def test_modpack_server(world: World, tmp_path: Path) -> None:
    server_id = world.server(software="fabric")
    layout = _app(world).state.layout
    loader = _servers(world)[0].loader_version
    pack = kept_pack(layout, server_id)
    pack.parent.mkdir(parents=True, exist_ok=True)
    pack.write_bytes(b"the pack")
    with world.setup.database.session() as session:
        session.add(
            ServerModpack(
                server_id=server_id,
                origin=ModpackOrigin.MODRINTH,
                project_id="abc",
                version_id="v1",
                name="Pack",
                version="1.0",
                minecraft_version="26.3",
                loader_version=str(loader),
                file_name="Pack.mrpack",
                contents={"files": [], "overrides": []},
                applied_at=datetime(2026, 12, 1, tzinfo=UTC),
            )
        )
        session.commit()
    package = _package(world, server_id, tmp_path)
    _delete(world, server_id)

    job = _import(world, package)

    assert job.phase is ImportPhase.DONE, (job.error_code, job.error_message)
    [server] = _servers(world)
    assert server.loader_version == loader
    with world.setup.database.session() as session:
        modpack = session.get(ServerModpack, server.id)
        assert modpack is not None
        assert (modpack.name, modpack.version_id, modpack.origin) == (
            "Pack",
            "v1",
            ModpackOrigin.MODRINTH,
        )
        assert modpack.applied_at == datetime(2026, 12, 1, tzinfo=UTC)
    assert kept_pack(layout, server.id).read_bytes() == b"the pack"


def _nothing_left(world: World, before: set[str]) -> None:
    layout = _app(world).state.layout
    assert {server.id for server in _servers(world)} == before
    assert {path.name for path in layout.servers_dir.iterdir()} == before
    assert {path.name for path in layout.backups_dir.iterdir()} <= before


def test_failure_leaves_nothing(world: World, tmp_path: Path) -> None:
    server_id = world.server()
    package = _package(world, server_id, tmp_path)
    world.setup.cdn.files.pop(VANILLA_URL)  # the server's jar cannot be downloaded

    job = _import(world, package)

    assert job.phase is ImportPhase.FAILED and job.error_code is not None
    _nothing_left(world, {server_id})
    until(lambda: not package.exists())  # removed just after the import says it failed


def test_corrupted_backup_leaves_nothing(world: World, tmp_path: Path) -> None:
    server_id = world.server()
    marker = b"MARKER-0123456789-MARKER"
    (world.folder(server_id) / "world").mkdir(exist_ok=True)
    (world.folder(server_id) / "world" / "level.dat").write_bytes(marker)  # stored as is
    package = _package(world, server_id, tmp_path)
    data = package.read_bytes()
    assert data.count(marker) == 1
    package.write_bytes(data.replace(marker, marker.lower()))

    job = _import(world, package)

    assert job.phase is ImportPhase.FAILED
    assert job.error_code == "backup_corrupted"
    _nothing_left(world, {server_id})


@pytest.mark.parametrize(
    ("table", "file_name"),
    [("plugins", "../../evil.jar"), ("datapacks", "C:evil.zip"), ("plugins", "sub/evil.jar")],
)
def test_unsafe_file_names_are_refused(
    world: World,
    tmp_path: Path,
    table: str,
    file_name: str,
) -> None:
    server_id = world.server()
    package = _package(world, server_id, tmp_path)
    trapped = tmp_path / "trapped.minecontrol.zip"
    row = {
        "project_id": "p",
        "project_name": "P",
        "version_id": "v",
        "version_name": "1",
        "file_name": file_name,
        "size_bytes": 1,
        "installed_at": "2026-12-01T00:00:00+00:00",
    }
    row |= (
        {"sha512": "a" * 128}
        if table == "datapacks"
        else {
            "source": "modrinth",
            "algorithm": "sha512",
            "digest": "a" * 128,
        }
    )

    def trap(entries: dict[str, bytes]) -> None:
        catalog = json.loads(entries["catalog.json"])
        catalog[table] = [row]
        entries["catalog.json"] = json.dumps(catalog).encode()

    _rewrite(package, trapped, trap)

    job = _import(world, trapped)

    assert job.phase is ImportPhase.FAILED
    assert job.error_code == "export_file_invalid"
    _nothing_left(world, {server_id})


def test_vanilla_optimized_is_kept(world: World, tmp_path: Path) -> None:
    server_id = world.server()
    with world.setup.database.session() as session:
        server = session.get(Server, server_id)
        assert server is not None
        server.vanilla_optimized = True
        session.commit()
    package = _package(world, server_id, tmp_path)
    _delete(world, server_id)

    job = _import(world, package)

    assert job.phase is ImportPhase.DONE, job.error_code
    (server,) = _servers(world)
    assert server.vanilla_optimized is True
