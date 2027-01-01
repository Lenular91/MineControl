"""Exporting a server, and importing it again."""

import shutil
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from minecontrol.db.models import Backup, BackupKind, Server
from minecontrol.services.backup_live import ConsoleSaver
from minecontrol.services.backups import BackupManager
from minecontrol.services.lifecycle import ServerStatus
from minecontrol.services.server_export import ExportJob, ExportPhase, ServerExporter
from minecontrol.services.server_import import ImportJob, ServerImporter
from support.processes import World, until
from support.servers import Setup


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


def _rewrite(source: Path, target: Path, change: Any) -> None:
    """Copy ``source`` into ``target``, letting ``change`` edit the entries."""
    with zipfile.ZipFile(source) as old:
        entries = {info.filename: old.read(info) for info in old.infolist()}
    change(entries)
    with zipfile.ZipFile(target, "w") as new:
        for name, data in entries.items():
            new.writestr(name, data)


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


def _import(world: World, package: Path, importer: ServerImporter | None = None) -> ImportJob:
    importer = importer or _importer(world)
    job = importer.start(package)
    until(lambda: importer.job(job.job_id).finished, timeout=90)
    return importer.job(job.job_id)


def _backups(world: World, server_id: str) -> list[Backup]:
    with world.setup.database.session() as session:
        return list(
            session.scalars(
                select(Backup).where(Backup.server_id == server_id).order_by(Backup.created_at)
            )
        )
