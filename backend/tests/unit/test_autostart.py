from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_processes import World
from test_server_create_api import Setup

from minecontrol.services.autostart import AutoStart
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.processes import ProcessState
from minecontrol.services.servers import ServerService


@pytest.fixture
def world(client: TestClient, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


def _autostart(world: World, **options: float) -> AutoStart:
    app: Any = world.client.app

    def lifecycle(session: Session) -> Lifecycle:
        return Lifecycle(
            ServerService(session, system_memory_mb=10**6), world.manager, app.state.orphans
        )

    return AutoStart(world.setup.database, lifecycle, poll_seconds=0.02, **options)


def _choose(world: World, server_id: str, *, start_with_app: bool = True) -> None:
    response = world.client.put(
        f"/api/v1/servers/{server_id}/reliability",
        json={
            "restart_on_crash": False,
            "daily_restart_time": None,
            "start_with_app": start_with_app,
        },
    )
    assert response.status_code == 200


def _events(world: World) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = world.client.get("/api/v1/events").json()["items"]
    return items


def _running(world: World, server_id: str) -> bool:
    info = world.manager.info(server_id)
    return info is not None and info.state is ProcessState.RUNNING


def test_chosen_servers_start_one_after_the_other(world: World) -> None:
    second = world.server(name="Beta", port=25571)
    first = world.server(name="Alpha", port=25570)
    left_alone = world.server(name="Gamma", port=25572)
    _choose(world, first)
    _choose(world, second)
    _choose(world, left_alone, start_with_app=False)

    started = _autostart(world).run()

    assert started == [first, second]  # in name order
    # Alpha was ready before Beta was started (events: newest first).
    messages = [event["message"] for event in reversed(_events(world))]
    assert messages.index("Serveur « Alpha » prêt") < messages.index("Démarrage de « Beta »")
    assert _running(world, first) and _running(world, second)
    assert world.runs(left_alone) == []
    kinds = [event["kind"] for event in _events(world)]
    assert kinds.count("server.autostarted") == 2


def test_a_server_without_an_accepted_eula_never_starts(world: World) -> None:
    server_id = world.server(accept_eula=False)
    _choose(world, server_id)

    started = _autostart(world).run()

    assert started == []
    assert world.runs(server_id) == []
    event = _events(world)[0]
    assert event["kind"] == "server.autostart_failed"
    assert "eula_not_accepted" in event["message"]
    eula = world.folder(server_id) / "eula.txt"
    assert not eula.exists() or "eula=true" not in eula.read_text(encoding="ascii")


def test_a_refused_start_does_not_stop_the_others(world: World) -> None:
    refused = world.server(name="Alpha", port=25570, accept_eula=False)
    fine = world.server(name="Beta", port=25571)
    _choose(world, refused)
    _choose(world, fine)

    started = _autostart(world).run()

    assert started == [fine]
    assert world.runs(refused) == []


def test_a_server_already_running_is_left_alone(world: World) -> None:
    server_id = world.server()
    _choose(world, server_id)
    world.manager.start(server_id)

    started = _autostart(world).run()

    assert started == []
    assert len(world.runs(server_id)) == 1


def test_a_slow_server_does_not_block_the_next_for_ever(world: World) -> None:
    slow = world.server(name="Alpha", port=25570, mode="slow")  # never ready
    other = world.server(name="Beta", port=25571)
    _choose(world, slow)
    _choose(world, other)

    started = _autostart(world, ready_timeout=0.3).run()

    assert started == [slow, other]


def test_closing_mine_control_stops_the_sequence(world: World) -> None:
    first = world.server(name="Alpha", port=25570, mode="slow")
    second = world.server(name="Beta", port=25571)
    _choose(world, first)
    _choose(world, second)
    autostart = _autostart(world)

    autostart.shutdown()  # before or while it runs
    started = autostart.run()

    assert second not in started


def test_autostart_is_wired_at_startup(client: TestClient) -> None:
    app: Any = client.app

    assert isinstance(app.state.autostart, AutoStart)
