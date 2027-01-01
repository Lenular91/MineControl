"""Backing up and restoring the worlds of a server."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from minecontrol.services.backups import BackupManager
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


def _restore(world: World, server_id: str, backup_id: str, confirm: str = "Survie") -> Any:
    return world.client.post(_url(server_id, f"/{backup_id}/restore"), params={"confirm": confirm})


def _finished(world: World, server_id: str) -> dict[str, Any]:
    until(lambda: _manager(world).job(server_id).finished)  # type: ignore[union-attr]
    job: dict[str, Any] = world.client.get(_url(server_id)).json()["job"]
    return job
