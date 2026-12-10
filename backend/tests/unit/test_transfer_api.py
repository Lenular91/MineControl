"""Export and import of a server through the API (ADR 0035)."""

import io
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_processes import World
from test_server_create_api import Setup

from minecontrol.services.server_package import read_package


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)


def _until(read: Any, done: Any, timeout: float = 30) -> Any:
    deadline = time.monotonic() + timeout
    while True:
        value = read()
        if done(value):
            return value
        assert time.monotonic() < deadline, value
        time.sleep(0.05)


def _export(world: World, server_id: str) -> dict[str, Any]:
    started = world.client.post(f"/api/v1/servers/{server_id}/export")
    assert started.status_code == 202, started.text
    assert started.json()["phase"] == "backing_up"
    job: dict[str, Any] = _until(
        lambda: world.client.get(f"/api/v1/servers/{server_id}/export").json(),
        lambda job: job["phase"] in {"done", "failed"},
    )
    return job


def _import(world: World, content: bytes, **params: Any) -> Any:
    return world.client.post(
        "/api/v1/servers/import",
        params={"size": len(content), **params},
        content=content,
        headers={"content-type": "application/octet-stream"},
    )


def _finished_import(world: World, job_id: str) -> dict[str, Any]:
    job: dict[str, Any] = _until(
        lambda: world.client.get(f"/api/v1/servers/import/{job_id}").json(),
        lambda job: job["phase"] in {"done", "failed"},
    )
    return job


def _uploads(world: World) -> list[Path]:
    app: Any = world.client.app
    folder: Path = app.state.layout.cache_dir / "uploads"
    return list(folder.iterdir()) if folder.is_dir() else []


def test_export_then_download(world: World, tmp_path: Path) -> None:
    server_id = world.server()
    assert world.client.get(f"/api/v1/servers/{server_id}/export").json() is None

    job = _export(world, server_id)

    assert job["phase"] == "done", job
    assert job["file_name"].startswith("Survie-") and job["file_name"].endswith(".minecontrol.zip")
    response = world.client.get(f"/api/v1/servers/{server_id}/export/file")
    assert response.status_code == 200
    assert 'filename="Survie-' in response.headers["content-disposition"]
    saved = tmp_path / "saved.minecontrol.zip"
    saved.write_bytes(response.content)
    assert read_package(saved).manifest.settings.name == "Survie"


def test_download_before_done(world: World) -> None:
    server_id = world.server()

    response = world.client.get(f"/api/v1/servers/{server_id}/export/file")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "export_not_ready"


def test_import_round_trip(world: World) -> None:
    server_id = world.server()
    _export(world, server_id)
    content = world.client.get(f"/api/v1/servers/{server_id}/export/file").content

    started = _import(world, content)

    assert started.status_code == 202, started.text
    job = _finished_import(world, started.json()["job_id"])
    assert job["phase"] == "done", job
    assert job["adjustments"] == [
        {"field": "name", "before": "Survie", "after": "Survie (2)"},
        {"field": "port", "before": "25565", "after": "25566"},
    ]
    names = [server["name"] for server in world.client.get("/api/v1/servers").json()["items"]]
    assert sorted(names) == ["Survie", "Survie (2)"]
    assert _uploads(world) == []


def test_import_too_large_for_disk(world: World) -> None:
    response = world.client.post(
        "/api/v1/servers/import",
        params={"size": 2**60},
        content=b"x",
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "insufficient_disk_space"
    assert _uploads(world) == []


def test_import_not_a_package(world: World) -> None:
    started = _import(world, io.BytesIO(b"not a zip").getvalue())

    assert started.status_code == 202, started.text
    job = _finished_import(world, started.json()["job_id"])
    assert job["phase"] == "failed"
    assert job["error_code"] == "export_file_invalid"
    assert job["server_id"] is None
    assert _uploads(world) == []


def test_unknown_import(world: World) -> None:
    response = world.client.get(f"/api/v1/servers/import/{'0' * 32}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "import_not_found"


def test_import_cut_short_leaves_nothing(world: World) -> None:
    def body() -> Iterator[bytes]:
        yield b"PK" + b"x" * 1000
        raise ConnectionError("the browser went away")

    with pytest.raises(ConnectionError):
        world.client.post(
            "/api/v1/servers/import",
            params={"size": 10_000},
            content=body(),
            headers={"content-type": "application/octet-stream"},
        )

    assert _uploads(world) == []
    assert world.client.get("/api/v1/servers").json()["items"] == []
