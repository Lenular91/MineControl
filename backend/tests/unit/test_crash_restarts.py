from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_processes import World, until
from test_server_create_api import Setup, _events

from minecontrol.db.models import StopReason
from minecontrol.services.crash_restarts import DELAYS, MAX_RESTARTS, WINDOW_SECONDS, CrashRestarter
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.servers import ServerService

ON = {"restart_on_crash": True, "daily_restart_time": None, "start_with_app": False}
OFF = {**ON, "restart_on_crash": False}


class ManualTimer:
    """A timer the test fires itself: no waiting."""

    def __init__(self, delay: float, action: Callable[[], None]) -> None:
        self.delay = delay
        self.action = action
        self.started = False
        self.cancelled = False

    def start(self) -> None:
        self.started = True

    def cancel(self) -> None:
        self.cancelled = True


class Restarts:
    def __init__(self, world: World) -> None:
        self.world = world
        self.now = 1000.0
        self.timers: list[ManualTimer] = []
        app: Any = world.client.app

        def lifecycle(session: Session) -> Lifecycle:
            return Lifecycle(
                ServerService(session, system_memory_mb=10**6),
                world.manager,
                app.state.orphans,
                restarts=self.restarter,
            )

        def timer(delay: float, action: Callable[[], None]) -> ManualTimer:
            created = ManualTimer(delay, action)
            self.timers.append(created)
            return created

        self.restarter = CrashRestarter(
            world.setup.database, lifecycle, clock=lambda: self.now, timer=timer
        )
        world.manager.exit_listeners.append(self.restarter.on_exit)
        app.state.crash_restarts = self.restarter  # read by the API

    def server(self, mode: str = "crash", reliability: dict[str, Any] = ON) -> str:
        server_id = self.world.server(mode=mode)
        response = self.world.client.put(
            f"/api/v1/servers/{server_id}/reliability", json=reliability
        )
        assert response.status_code == 200
        return server_id

    def crash(self, server_id: str, timers: int) -> None:
        """Wait until the server crashed and its exit was handled."""
        until(lambda: self.world.manager.info(server_id) is None)
        until(lambda: len(self.timers) >= timers or _abandoned(self.world.client))

    def fire(self) -> None:
        self.timers[-1].action()


def _abandoned(client: TestClient) -> bool:
    return "server.crash_restart_abandoned" in _events(client)


@pytest.fixture
def world(client: TestClient, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


@pytest.fixture
def restarts(world: World) -> Restarts:
    return Restarts(world)


def test_a_crashed_server_is_started_again_three_times_then_given_up(
    restarts: Restarts, world: World
) -> None:
    server_id = restarts.server()

    world.manager.start(server_id)
    for attempt in range(1, MAX_RESTARTS + 1):
        restarts.crash(server_id, attempt)
        pending = restarts.restarter.pending(server_id)
        assert pending is not None
        assert (pending.attempt, pending.max_attempts) == (attempt, MAX_RESTARTS)
        assert restarts.timers[-1].delay == DELAYS[attempt - 1]
        restarts.fire()  # starts it: it crashes again
    restarts.crash(server_id, MAX_RESTARTS + 1)

    until(lambda: _abandoned(world.client))
    assert restarts.restarter.pending(server_id) is None
    body = world.client.get(f"/api/v1/servers/{server_id}").json()
    assert body["crash_restart"] is None
    assert body["crash_restart_abandoned"] is True
    assert len(restarts.timers) == MAX_RESTARTS
    assert len(world.runs(server_id)) == MAX_RESTARTS + 1
    assert all(run.stop_reason is StopReason.CRASHED for run in world.runs(server_id))
    assert _events(world.client).count("server.crash_restart_scheduled") == MAX_RESTARTS


def test_crashes_older_than_the_window_are_forgotten(restarts: Restarts, world: World) -> None:
    server_id = restarts.server()

    world.manager.start(server_id)
    restarts.crash(server_id, 1)
    restarts.now += WINDOW_SECONDS + 1
    restarts.fire()
    restarts.crash(server_id, 2)

    pending = restarts.restarter.pending(server_id)
    assert pending is not None and pending.attempt == 1  # a new series


def test_after_giving_up_a_start_gets_its_restarts_again(restarts: Restarts, world: World) -> None:
    server_id = restarts.server()
    world.manager.start(server_id)
    for attempt in range(1, MAX_RESTARTS + 1):
        restarts.crash(server_id, attempt)
        restarts.fire()
    restarts.crash(server_id, MAX_RESTARTS + 1)
    until(lambda: _abandoned(world.client))

    lifecycle = restarts.restarter.lifecycle
    with world.setup.database.session() as session:
        lifecycle(session).start(server_id)  # by the user
    assert not restarts.restarter.abandoned(server_id)
    restarts.crash(server_id, MAX_RESTARTS + 1)

    pending = restarts.restarter.pending(server_id)
    assert pending is not None and pending.attempt == 1


def test_nothing_happens_when_the_setting_is_off(restarts: Restarts, world: World) -> None:
    server_id = restarts.server(reliability=OFF)

    world.manager.start(server_id)
    until(lambda: world.manager.info(server_id) is None)
    until(lambda: _events(world.client)[0] == "server.crashed")

    assert restarts.timers == []
    assert restarts.restarter.pending(server_id) is None


def test_a_stop_asked_by_the_user_is_not_a_crash(restarts: Restarts, world: World) -> None:
    server_id = restarts.server(mode="")

    world.manager.start(server_id)
    world.manager.stop(server_id)
    until(lambda: world.manager.info(server_id) is None)
    until(lambda: _events(world.client)[0] == "server.stopped")

    assert restarts.timers == []


@pytest.mark.parametrize(
    "meanwhile",
    ["started by the user", "setting turned off", "deleted"],
)
def test_a_due_restart_does_nothing_when_things_changed(
    restarts: Restarts, world: World, meanwhile: str
) -> None:
    server_id = restarts.server()
    world.manager.start(server_id)
    restarts.crash(server_id, 1)
    (world.folder(server_id) / "fake-mode.txt").write_text("", encoding="utf-8")

    if meanwhile == "started by the user":
        world.manager.start(server_id)
        until(lambda: world.manager.info(server_id) is not None)
    elif meanwhile == "setting turned off":
        world.client.put(f"/api/v1/servers/{server_id}/reliability", json=OFF)
    else:
        name = world.client.get(f"/api/v1/servers/{server_id}").json()["name"]
        world.client.delete(f"/api/v1/servers/{server_id}", params={"confirm": name})
    restarts.fire()

    expected_runs = {"started by the user": 2, "setting turned off": 1, "deleted": 0}[meanwhile]
    assert len(world.runs(server_id)) == expected_runs
    assert "server.crash_restart_failed" not in _events(world.client)


def test_a_refused_restart_is_recorded(restarts: Restarts, world: World) -> None:
    server_id = restarts.server()
    world.manager.start(server_id)
    restarts.crash(server_id, 1)

    world.port_free = False  # another program took the port
    restarts.fire()

    events = world.client.get("/api/v1/events").json()["items"]
    assert events[0]["kind"] == "server.crash_restart_failed"
    assert "port_unavailable" in events[0]["message"]
    assert len(world.runs(server_id)) == 1


def test_the_server_says_when_it_will_be_started_again(restarts: Restarts, world: World) -> None:
    server_id = restarts.server()
    world.manager.start(server_id)
    restarts.crash(server_id, 1)

    body = world.client.get(f"/api/v1/servers/{server_id}").json()

    assert body["status"] == "stopped"
    assert body["crash_restart_abandoned"] is False
    assert body["crash_restart"]["attempt"] == 1
    assert body["crash_restart"]["max_attempts"] == MAX_RESTARTS
    assert body["crash_restart"]["at"]


def test_closing_mine_control_cancels_restarts(restarts: Restarts, world: World) -> None:
    server_id = restarts.server()
    world.manager.start(server_id)
    restarts.crash(server_id, 1)

    restarts.restarter.shutdown()

    assert restarts.timers[0].cancelled
    assert restarts.restarter.pending(server_id) is None
    restarts.fire()
    assert len(world.runs(server_id)) == 1
    restarts.restarter.on_exit(server_id, StopReason.CRASHED)  # a late exit
    assert len(restarts.timers) == 1


def test_crash_restarts_are_wired_at_startup(client: TestClient) -> None:
    app: Any = client.app

    assert app.state.crash_restarts.on_exit in app.state.processes.exit_listeners


@pytest.mark.parametrize(
    "reason", [reason for reason in StopReason if reason is not StopReason.CRASHED]
)
def test_only_a_crash_leads_to_a_restart(
    restarts: Restarts, world: World, reason: StopReason
) -> None:
    server_id = restarts.server(mode="")

    restarts.restarter.on_exit(server_id, reason)

    assert restarts.timers == []
