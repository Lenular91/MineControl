from collections.abc import Iterator
from datetime import date, datetime, time, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_processes import World, until
from test_server_create_api import Setup, _events

from minecontrol.services.daily_restarts import GIVE_UP, DailyRestarts, warning_text
from minecontrol.services.lifecycle import Lifecycle
from minecontrol.services.processes import ProcessState
from minecontrol.services.servers import ServerService

DAY = date(2026, 12, 7)


def at(hour: int, minute: int, second: int = 0, day: date = DAY) -> datetime:
    return datetime.combine(day, time(hour, minute, second)).astimezone()


class Daily:
    def __init__(self, world: World) -> None:
        self.world = world
        self.now = at(3, 50)
        app: Any = world.client.app
        self.app = app

        def lifecycle(session: Session) -> Lifecycle:
            return Lifecycle(
                ServerService(session, system_memory_mb=10**6),
                world.manager,
                app.state.orphans,
                backups=app.state.backups,
                daily=self.restarts,
            )

        self.restarts = DailyRestarts(world.setup.database, lifecycle, clock=lambda: self.now)
        app.state.daily_restarts = self.restarts  # read by the API

    def server(self, restart_at: str | None = "04:00", *, running: bool = True) -> str:
        server_id = self.world.server()
        response = self.world.client.put(
            f"/api/v1/servers/{server_id}/reliability",
            json={
                "restart_on_crash": False,
                "daily_restart_time": restart_at,
                "start_with_app": False,
            },
        )
        assert response.status_code == 200
        if running:
            self.world.manager.start(server_id)
            until(lambda: self.ready(server_id))
        return server_id

    def ready(self, server_id: str) -> bool:
        info = self.world.manager.info(server_id)
        return info is not None and info.state is ProcessState.RUNNING

    def tick(self, now: datetime) -> None:
        self.now = now
        self.restarts.tick()

    def said(self, server_id: str) -> list[str]:
        return [
            line.split("say ", 1)[1]
            for line in self.world.manager.output(server_id)
            if "say Redémarrage" in line and "Received" not in line
        ]


@pytest.fixture
def world(client: TestClient, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    world = World(client, Setup(client, tmp_path, monkeypatch))
    yield world
    world.manager.shutdown(timeout=2)
    for managed in list(world.manager._servers.values()):
        managed.process.kill()
        managed.exited.wait(5)


@pytest.fixture
def daily(world: World) -> Daily:
    return Daily(world)


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (300, "Redémarrage du serveur dans 5 minutes."),
        (60, "Redémarrage du serveur dans 1 minute."),
        (30, "Redémarrage du serveur dans 30 secondes."),
        (15.4, "Redémarrage du serveur dans 15 secondes."),
        (0.2, "Redémarrage du serveur dans 1 seconde."),
    ],
)
def test_warning_texts(seconds: float, text: str) -> None:
    assert warning_text(seconds) == text


def test_players_are_warned_then_the_server_restarts_once(daily: Daily, world: World) -> None:
    server_id = daily.server()
    url = f"/api/v1/servers/{server_id}"

    daily.tick(at(3, 50))
    assert daily.restarts.countdown(server_id) is None
    assert world.client.get(url).json()["scheduled_restart_at"] is None

    for now in (at(3, 55), at(3, 55, 30), at(3, 59), at(3, 59, 30), at(3, 59, 50)):
        daily.tick(now)
    until(lambda: len(daily.said(server_id)) == 4)
    assert daily.said(server_id) == [
        "Redémarrage du serveur dans 5 minutes.",
        "Redémarrage du serveur dans 1 minute.",
        "Redémarrage du serveur dans 30 secondes.",
        "Redémarrage du serveur dans 10 secondes.",
    ]
    assert daily.restarts.countdown(server_id) == at(4, 0)
    assert world.client.get(url).json()["scheduled_restart_at"] is not None

    daily.tick(at(4, 0))
    until(lambda: len(world.runs(server_id)) == 2 and daily.ready(server_id))
    daily.tick(at(4, 0, 30))
    daily.tick(at(4, 5))

    assert len(world.runs(server_id)) == 2  # once a day
    assert daily.restarts.countdown(server_id) is None
    assert "server.daily_restart" in _events(world.client)


def test_a_server_up_mid_countdown_is_told_the_time_left(daily: Daily, world: World) -> None:
    server_id = daily.server()

    daily.tick(at(3, 59, 45))

    until(lambda: daily.said(server_id) == ["Redémarrage du serveur dans 15 secondes."])


def test_a_stopped_server_stays_stopped(daily: Daily, world: World) -> None:
    server_id = daily.server(running=False)

    daily.tick(at(3, 55))
    daily.tick(at(4, 0))

    assert world.runs(server_id) == []
    assert "server.daily_restart" not in _events(world.client)


def test_a_time_missed_is_not_caught_up(daily: Daily, world: World) -> None:
    server_id = daily.server()

    daily.tick(at(4, 5))  # MineControl was closed at 04:00
    daily.tick(at(4, 6))

    assert len(world.runs(server_id)) == 1
    assert daily.said(server_id) == []


def test_turning_it_off_stops_a_countdown(daily: Daily, world: World) -> None:
    server_id = daily.server()
    daily.tick(at(3, 55))

    world.client.put(
        f"/api/v1/servers/{server_id}/reliability",
        json={"restart_on_crash": False, "daily_restart_time": None, "start_with_app": False},
    )
    daily.tick(at(3, 59))
    daily.tick(at(4, 0))

    assert daily.restarts.countdown(server_id) is None
    assert len(world.runs(server_id)) == 1


def test_a_backup_in_progress_delays_the_restart(
    daily: Daily, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id = daily.server()
    busy = {"value": True}
    monkeypatch.setattr(daily.app.state.backups, "busy", lambda _server_id: busy["value"])
    daily.tick(at(3, 55))

    daily.tick(at(4, 0))
    daily.tick(at(4, 3))
    assert len(world.runs(server_id)) == 1  # waiting for the backup

    busy["value"] = False
    daily.tick(at(4, 4))
    until(lambda: len(world.runs(server_id)) == 2)


def test_a_server_busy_too_long_skips_the_day(
    daily: Daily, world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    server_id = daily.server()
    monkeypatch.setattr(daily.app.state.backups, "busy", lambda _server_id: True)
    daily.tick(at(3, 55))
    daily.tick(at(4, 0))

    daily.tick(at(4, 0) + GIVE_UP)
    daily.tick(at(4, 0) + GIVE_UP + timedelta(minutes=1))

    assert len(world.runs(server_id)) == 1
    assert _events(world.client).count("server.daily_restart_skipped") == 1


def test_a_countdown_crosses_midnight(daily: Daily, world: World) -> None:
    server_id = daily.server("00:02")

    daily.tick(at(23, 58))

    tomorrow = DAY + timedelta(days=1)
    assert daily.restarts.countdown(server_id) == at(0, 2, day=tomorrow)
    until(lambda: daily.said(server_id) == ["Redémarrage du serveur dans 4 minutes."])


def test_daily_restarts_run_at_startup(client: TestClient) -> None:
    app: Any = client.app

    restarts: DailyRestarts = app.state.daily_restarts
    assert restarts._thread is not None and restarts._thread.is_alive()
