from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_orphans import Orphans
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.db.models import StopReason

MISSING = "0" * 32


@pytest.fixture
def orphans(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Orphans]:
    orphans = Orphans(World(client, Setup(client, tmp_path, monkeypatch)))
    app: Any = client.app
    app.state.orphans = orphans.manager
    yield orphans
    world = orphans.world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)
    orphans.manager.shutdown()
    for process in orphans.processes:
        if process.poll() is None:
            process.kill()
        process.wait(5)
        for pipe in (process.stdin, process.stdout):
            if pipe is not None:
                pipe.close()


def _status(client: TestClient, server_id: str) -> str:
    status: str = client.get(f"/api/v1/servers/{server_id}").json()["status"]
    return status


def _error(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


# --------------------------------------------------------------------------- managed servers


def test_start_then_stop(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server()
    assert client.get(f"/api/v1/servers/{server_id}").json()["status"] == "stopped"

    response = client.post(f"/api/v1/servers/{server_id}/start")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "starting" and body["running"] is True
    assert body["process"]["pid"] > 0 and body["process"]["ready_at"] is None
    until(lambda: _status(client, server_id) == "running")
    process = client.get(f"/api/v1/servers/{server_id}").json()["process"]
    assert process["ready_at"] is not None and process["graceful_stop_available"]

    listing = client.get("/api/v1/servers").json()
    assert listing["running"] == 1 and listing["items"][0]["status"] == "running"

    stopped = client.post(f"/api/v1/servers/{server_id}/stop")
    assert stopped.status_code == 200
    assert stopped.json()["status"] in ("stopping", "stopped")
    until(lambda: _status(client, server_id) == "stopped")
    assert client.get(f"/api/v1/servers/{server_id}").json()["process"] is None
    [run] = world.runs(server_id)
    assert run.stop_reason is StopReason.REQUESTED


def test_restart(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server()
    first = client.post(f"/api/v1/servers/{server_id}/start").json()["process"]["pid"]
    until(lambda: _status(client, server_id) == "running")

    assert client.post(f"/api/v1/servers/{server_id}/restart").status_code == 200

    until(lambda: len(world.runs(server_id)) == 2)
    until(lambda: _status(client, server_id) == "running")
    pid = client.get(f"/api/v1/servers/{server_id}").json()["process"]["pid"]
    assert pid != first


def test_restart_a_stopped_server_starts_it(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server()

    response = client.post(f"/api/v1/servers/{server_id}/restart")

    assert response.status_code == 200 and response.json()["status"] == "starting"


def test_forced_stop_is_confirmed_by_the_name(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server(mode="ignore-stop")
    client.post(f"/api/v1/servers/{server_id}/start")
    url = f"/api/v1/servers/{server_id}/force-stop"

    assert client.post(url).status_code == 422  # no confirmation
    wrong = client.post(url, params={"confirm": "Autre"})
    assert wrong.status_code == 422 and _error(wrong) == "confirmation_mismatch"
    early = client.post(url, params={"confirm": "Survie"})
    assert early.status_code == 409 and _error(early) == "graceful_stop_pending"

    stopping = client.post(f"/api/v1/servers/{server_id}/stop").json()
    assert stopping["status"] == "stopping" and not stopping["process"]["can_force_stop"]
    until(lambda: client.get(f"/api/v1/servers/{server_id}").json()["process"]["can_force_stop"])

    assert client.post(url, params={"confirm": " survie "}).status_code == 200
    until(lambda: _status(client, server_id) == "stopped")
    [run] = world.runs(server_id)
    assert run.stop_reason is StopReason.KILLED


# --------------------------------------------------------------------------- errors


@pytest.mark.parametrize("action", ["start", "stop", "restart"])
def test_unknown_server(orphans: Orphans, action: str) -> None:
    response = orphans.world.client.post(f"/api/v1/servers/{MISSING}/{action}")

    assert response.status_code == 404 and _error(response) == "server_not_found"


def test_stop_a_stopped_server(orphans: Orphans) -> None:
    server_id = orphans.world.server()

    response = orphans.world.client.post(f"/api/v1/servers/{server_id}/stop")

    assert response.status_code == 409 and _error(response) == "server_not_running"


@pytest.mark.parametrize(
    ("overrides", "code"),
    [({"java": False}, "java_not_installed"), ({"accept_eula": False}, "eula_not_accepted")],
)
def test_start_refused(orphans: Orphans, overrides: dict[str, Any], code: str) -> None:
    server_id = orphans.world.server(**overrides)

    response = orphans.world.client.post(f"/api/v1/servers/{server_id}/start")

    assert response.status_code == 422 and _error(response) == code
    assert _status(orphans.world.client, server_id) == "stopped"


# --------------------------------------------------------------------------- orphans


def test_an_orphan_is_reported_and_cannot_be_started(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server()
    process = orphans.crash_leaving(server_id)
    orphans.manager.scan()

    body = client.get(f"/api/v1/servers/{server_id}").json()
    assert body["status"] == "orphaned" and body["running"] is True
    assert body["process"]["pid"] == process.pid
    assert body["process"]["can_force_stop"] and not body["process"]["graceful_stop_available"]
    assert client.get("/api/v1/servers").json()["running"] == 1

    for action in ("start", "restart"):
        response = client.post(f"/api/v1/servers/{server_id}/{action}")
        assert response.status_code == 409 and _error(response) == "server_orphaned"
    stop = client.post(f"/api/v1/servers/{server_id}/stop")
    assert stop.status_code == 422 and _error(stop) == "graceful_stop_unavailable"


def test_forced_stop_of_an_orphan(orphans: Orphans) -> None:
    client, world = orphans.world.client, orphans.world
    server_id = world.server()
    process = orphans.crash_leaving(server_id)
    orphans.manager.scan()

    response = client.post(f"/api/v1/servers/{server_id}/force-stop", params={"confirm": "Survie"})

    assert response.status_code == 200
    until(lambda: _status(client, server_id) == "stopped")
    assert process.wait(5) != 0
    [run] = world.runs(server_id)
    assert run.stop_reason is StopReason.KILLED
