from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.main import running_processes
from minecontrol.services.metrics import MetricsSampler

MISSING = "0" * 32


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    app: Any = client.app
    world.manager.console = app.state.console  # its listener counts the players
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


def _sampler(world: World) -> MetricsSampler:
    app: Any = world.client.app
    sampler: MetricsSampler = app.state.metrics
    return sampler


def _running(world: World) -> str:
    server_id = world.server()
    world.manager.start(server_id)
    until(lambda: any("Done" in line for line in world.manager.output(server_id)))
    return server_id


def _metrics(world: World, server_id: str) -> Any:
    response = world.client.get(f"/api/v1/servers/{server_id}/metrics")
    assert response.status_code == 200
    return response.json()


def test_a_running_server_reports_what_it_uses(world: World) -> None:
    server_id = _running(world)
    sampler = _sampler(world)
    sampler.sample()
    sampler.sample()

    process = world.client.get(f"/api/v1/servers/{server_id}").json()["process"]
    assert process["metrics"]["memory_bytes"] > 1_000_000
    assert process["metrics"]["cpu_percent"] is not None
    assert process["metrics"]["players_online"] == 0
    assert process["metrics"]["players_source"] == "console"  # the fake has no MSMP

    body = _metrics(world, server_id)
    assert body["status"] == "running" and body["live"]
    assert body["interval_seconds"] == sampler.interval
    assert body["uptime_seconds"] > 0
    assert body["memory_max_bytes"] == 2048 * 2**20 and body["max_players"] == 20
    assert body["tps"] is None
    assert body["players"] == {"source": "console", "online": 0, "names": []}
    assert len(body["samples"]) >= 2
    assert body["samples"][-1]["memory_bytes"] == process["metrics"]["memory_bytes"]


def test_players_seen_in_the_console_are_counted(world: World) -> None:
    server_id = _running(world)
    for command in ("fake-join Alex", "fake-join Steve", "fake-leave Alex"):
        world.manager.send_command(server_id, command)
    until(lambda: any("Alex left" in line for line in world.manager.output(server_id)))

    _sampler(world).sample()

    body = _metrics(world, server_id)
    assert body["players"] == {"source": "console", "online": 1, "names": ["Steve"]}
    assert body["samples"][-1]["players"] == 1
    listing = world.client.get("/api/v1/servers").json()["items"][0]
    assert listing["process"]["metrics"]["players_online"] == 1


def test_a_stopped_server_keeps_the_history_of_its_last_run(world: World) -> None:
    server_id = _running(world)
    _sampler(world).sample()
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)

    body = _metrics(world, server_id)

    assert body["status"] == "stopped" and not body["live"]
    assert body["uptime_seconds"] is None and body["players"] is None
    assert len(body["samples"]) >= 1
    assert world.client.get(f"/api/v1/servers/{server_id}").json()["process"] is None


def test_a_server_never_started_has_no_measure(world: World) -> None:
    server_id = world.server()

    body = _metrics(world, server_id)

    assert body["status"] == "stopped" and not body["live"]
    assert body["samples"] == [] and body["players"] is None and body["uptime_seconds"] is None


def test_before_the_first_measure_a_process_has_no_metrics(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    app: Any = world.client.app
    # A sampler that never ran (restored before the app's own is shut down).
    monkeypatch.setattr(app.state, "metrics", MetricsSampler(lambda: running_processes(app)))
    server_id = _running(world)

    process = world.client.get(f"/api/v1/servers/{server_id}").json()["process"]
    body = _metrics(world, server_id)

    assert process["pid"] > 0 and process["metrics"] is None
    assert body["status"] == "running" and not body["live"] and body["samples"] == []
    assert body["uptime_seconds"] > 0  # known from the process itself


def test_unknown_server(world: World) -> None:
    response = world.client.get(f"/api/v1/servers/{MISSING}/metrics")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "server_not_found"
