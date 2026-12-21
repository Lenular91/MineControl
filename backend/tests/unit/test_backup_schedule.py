from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from test_processes import World, until
from test_server_create_api import Setup

from minecontrol.db.types import utc_now
from minecontrol.services.backup_schedule import BackupScheduler
from minecontrol.services.backups import BackupManager
from minecontrol.services.errors import RuleViolationError
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.processes import ProcessState
from minecontrol.services.servers import ServerService


@pytest.fixture
def world(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


def _backups(world: World) -> BackupManager:
    app: Any = world.client.app
    backups: BackupManager = app.state.backups
    return backups


class Clock:
    def __init__(self) -> None:
        self.now = utc_now()

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


def _scheduler(world: World, clock: Clock) -> BackupScheduler:
    app: Any = world.client.app
    return BackupScheduler(
        world.setup.database,
        _backups(world),
        lambda session: Lifecycle(
            ServerService(session, system_memory_mb=10**6),
            world.manager,
            app.state.orphans,
            backups=_backups(world),
        ),
        clock=clock,
    )


def _schedule(world: World, server_id: str, **body: Any) -> Any:
    return world.client.put(f"/api/v1/servers/{server_id}/backups/schedule", json=body)


def _listing(world: World, server_id: str) -> dict[str, Any]:
    listing: dict[str, Any] = world.client.get(f"/api/v1/servers/{server_id}/backups").json()
    return listing


def _wait(world: World, server_id: str) -> dict[str, Any]:
    until(lambda: _backups(world).job(server_id).finished)  # type: ignore[union-attr]
    return _listing(world, server_id)


def _start(world: World, server_id: str) -> None:
    assert world.client.post(f"/api/v1/servers/{server_id}/start").status_code == 200
    until(lambda: (info := world.manager.info(server_id)) and info.state is ProcessState.RUNNING)


def _stop(world: World, server_id: str) -> None:
    world.client.post(f"/api/v1/servers/{server_id}/stop")
    until(
        lambda: (
            world.manager.info(server_id) is None
            and world.runs(server_id)[-1].stopped_at is not None
        )
    )


# --------------------------------------------------------------------------- settings


def test_set_and_clear_the_schedule(world: World) -> None:
    server_id = world.server()
    assert _listing(world, server_id)["schedule"] == {"interval_hours": None, "keep": 7}

    response = _schedule(world, server_id, interval_hours=6, keep=3)

    assert response.status_code == 200 and response.json() == {"interval_hours": 6, "keep": 3}
    assert _listing(world, server_id)["schedule"] == {"interval_hours": 6, "keep": 3}
    assert _schedule(world, server_id, interval_hours=None).json()["interval_hours"] is None
    assert _listing(world, server_id)["schedule"]["interval_hours"] is None
    events = world.client.get("/api/v1/events", params={"server_id": server_id}).json()["items"]
    messages = [event["message"] for event in events]
    assert "Sauvegardes automatiques de « Survie » : toutes les 6 h, 3 gardées" in messages
    assert "Sauvegardes automatiques de « Survie » désactivées" in messages


def test_invalid_settings(world: World) -> None:
    server_id = world.server()

    interval = _schedule(world, server_id, interval_hours=5)
    keep = _schedule(world, server_id, interval_hours=6, keep=0)
    missing = _schedule(world, "0" * 32, interval_hours=6)

    assert interval.status_code == 422
    assert interval.json()["error"]["code"] == "invalid_backup_interval"
    assert keep.status_code == 422
    assert missing.status_code == 404


# --------------------------------------------------------------------------- scheduler


def test_a_server_that_never_ran_is_not_backed_up(world: World) -> None:
    server_id = world.server()
    _schedule(world, server_id, interval_hours=1)

    assert _scheduler(world, Clock()).tick() == []


def test_a_stopped_server_gets_one_backup_after_it_ran(world: World) -> None:
    server_id = world.server()
    _schedule(world, server_id, interval_hours=6)
    _start(world, server_id)
    _stop(world, server_id)
    clock = Clock()
    scheduler = _scheduler(world, clock)

    assert scheduler.tick() == [server_id]
    [item] = _wait(world, server_id)["items"]
    clock.advance(hours=7)
    later = scheduler.tick()  # did not run since

    assert item["kind"] == "automatic" and not item["running"]
    assert later == []


def test_a_running_server_is_backed_up_at_each_interval(world: World) -> None:
    server_id = world.server()
    _schedule(world, server_id, interval_hours=1, keep=2)
    _start(world, server_id)
    manual = world.client.post(f"/api/v1/servers/{server_id}/backups", json={})
    assert manual.status_code == 202
    _wait(world, server_id)
    clock = Clock()
    scheduler = _scheduler(world, clock)

    assert scheduler.tick() == []  # the manual backup is recent
    for _ in range(3):
        clock.advance(hours=1, minutes=1)
        assert scheduler.tick() == [server_id]
        listing = _wait(world, server_id)

    kinds = [item["kind"] for item in listing["items"]]
    assert kinds.count("automatic") == 2 and kinds.count("manual") == 1  # pruned, manual kept
    assert all(item["running"] for item in listing["items"])
    folder = _backups(world).directory(server_id)
    assert len(list(folder.glob("*.zip"))) == 3


def test_retention_finishes_before_the_job_is_published_as_done(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    sid = world.server()
    _schedule(world, sid, interval_hours=1, keep=2)
    _start(world, sid)
    manager = _backups(world)
    prune = manager._prune
    observed: list[bool] = []

    def inspect(server_id: str, keep: int) -> None:
        job = manager.job(server_id)
        assert job is not None
        observed.append(job.finished)
        prune(server_id, keep)

    monkeypatch.setattr(manager, "_prune", inspect)
    clock = Clock()
    clock.advance(hours=2)
    assert _scheduler(world, clock).tick() == [sid]
    _wait(world, sid)
    assert observed == [False]


def test_a_failed_attempt_waits_before_trying_again(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id = world.server()
    _schedule(world, server_id, interval_hours=6)
    _start(world, server_id)

    def full(*args: Any, **kwargs: Any) -> Any:
        raise RuleViolationError("insufficient_disk_space", "Not enough free disk space.")

    monkeypatch.setattr("minecontrol.services.backups.check_free_space", full)
    clock = Clock()
    scheduler = _scheduler(world, clock)

    assert scheduler.tick() == [server_id]
    assert _wait(world, server_id)["job"]["phase"] == "failed"
    clock.advance(minutes=30)
    assert scheduler.tick() == []
    clock.advance(minutes=31)
    assert scheduler.tick() == [server_id]


def test_a_starting_server_waits(world: World) -> None:
    server_id = world.server(mode="slow")
    _schedule(world, server_id, interval_hours=1)
    world.client.post(f"/api/v1/servers/{server_id}/start")

    assert _scheduler(world, Clock()).tick() == []
