import json
import os
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import Engine, func, select

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.models import (
    Difficulty,
    GameMode,
    PlayerStatSnapshot,
    Server,
    ServerSoftware,
    StopReason,
)
from minecontrol.services.stat_history import Period, StatHistory, period_start, subtract

ALEX = "0f4c8a2e-1b2c-4d5e-8f90-123456789abc"
BOB = "9a8b7c6d-5e4f-4a3b-9c2d-1e0f9a8b7c6d"
PARIS = timezone(timedelta(hours=1))


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)  # a Wednesday

    def __call__(self) -> datetime:
        return self.now


class World:
    def __init__(self, engine: Engine, root: Path) -> None:
        self.database = Database(engine, expected_revision="0015")
        self.layout = DataLayout(root)
        self.clock = Clock()
        self.history = StatHistory(self.database, self.layout, clock=self.clock)
        with self.database.session() as session:
            server = Server(
                name="Survie",
                software=ServerSoftware.VANILLA,
                minecraft_version="26.3",
                java_major=25,
                memory_min_mb=1024,
                memory_max_mb=4096,
                port=25565,
                max_players=10,
                gamemode=GameMode.SURVIVAL,
                difficulty=Difficulty.NORMAL,
            )
            session.add(server)
            session.commit()
            self.server_id = server.id

    def play(self, uuid: str, ticks: int, mined: int = 0) -> None:
        """Minecraft writes the player's file, now."""
        folder = self.layout.servers_dir / self.server_id / "world" / "stats"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{uuid}.json"
        document = {
            "stats": {
                "minecraft:custom": {"minecraft:play_time": ticks},
                "minecraft:mined": {"minecraft:stone": mined},
            }
        }
        path.write_text(json.dumps(document), encoding="utf-8")
        stamp = self.clock.now.timestamp()
        os.utime(path, (stamp, stamp))

    def later(self, **delta: float) -> None:
        self.clock.now += timedelta(**delta)

    def count(self) -> int:
        with self.database.session() as session:
            return session.scalar(select(func.count()).select_from(PlayerStatSnapshot)) or 0


@pytest.fixture
def world(engine: Engine, tmp_path: Path) -> Iterator[World]:
    yield World(engine, tmp_path / "Data")


def _play(stats: dict[str, dict[str, int]]) -> int:
    return stats.get("minecraft:custom", {}).get("minecraft:play_time", 0)


def test_snapshot_only_when_changed(world: World) -> None:
    world.play(ALEX, 100)
    world.later(minutes=1)

    assert world.history.snapshot(world.server_id) == 1
    world.later(hours=1)
    assert world.history.snapshot(world.server_id) == 0  # nothing played since
    world.play(ALEX, 200)
    world.later(minutes=1)
    assert world.history.snapshot(world.server_id) == 1
    assert world.count() == 2


def test_week_starts_monday_local() -> None:
    now = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)  # Wednesday

    assert period_start(Period.WEEK, now, PARIS) == datetime(2026, 11, 29, 23, 0, tzinfo=UTC)
    assert period_start(Period.TOTAL, now, PARIS) is None


def test_month_starts_on_the_first() -> None:
    now = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)

    assert period_start(Period.MONTH, now, PARIS) == datetime(2026, 11, 30, 23, 0, tzinfo=UTC)


def test_baseline_is_last_snapshot_before_start(world: World) -> None:
    world.play(ALEX, 100)
    world.history.snapshot(world.server_id)
    world.later(days=1)
    world.play(ALEX, 300)
    world.history.snapshot(world.server_id)
    start = world.clock.now + timedelta(hours=1)  # the period begins after it
    world.later(days=1)

    base, since = world.history.baseline(world.server_id, ALEX, start, {})

    assert (_play(base), since) == (300, None)


def test_new_player_counts_from_zero(world: World) -> None:
    world.play(ALEX, 100)
    world.history.snapshot(world.server_id)  # the server's history begins
    start = world.clock.now + timedelta(hours=1)
    world.later(days=1)
    world.play(BOB, 50)  # joined after the start of the period

    base, since = world.history.baseline(world.server_id, BOB, start, {"x": {"y": 1}})

    assert (base, since) == ({}, None)


def test_history_started_after_period_start(world: World) -> None:
    start = world.clock.now - timedelta(days=2)
    world.play(ALEX, 100)
    world.history.snapshot(world.server_id)
    first = world.clock.now

    base, since = world.history.baseline(world.server_id, ALEX, start, {})

    assert (_play(base), since) == (100, first)


def test_no_history_yet_counts_nothing(world: World) -> None:
    current = {"minecraft:custom": {"minecraft:play_time": 500}}

    base, since = world.history.baseline(world.server_id, ALEX, world.clock.now, current)

    assert (base, since) == (current, world.clock.now)


def test_world_reset_takes_the_current_value() -> None:
    base = {"minecraft:custom": {"minecraft:play_time": 5000, "minecraft:jump": 10}}
    current = {"minecraft:custom": {"minecraft:play_time": 300, "minecraft:jump": 12}}

    assert subtract(current, base) == {
        "minecraft:custom": {"minecraft:play_time": 300, "minecraft:jump": 2}
    }
    assert subtract(current, {}) == current


def test_snapshot_on_exit(world: World) -> None:
    world.play(ALEX, 100)
    world.later(minutes=1)

    world.history.on_exit(world.server_id, StopReason.REQUESTED)

    assert world.count() == 1


def test_daily_play_series(world: World) -> None:
    for day, ticks in enumerate((100, 400, 900)):
        world.play(ALEX, ticks)
        world.later(minutes=1)
        world.history.snapshot(world.server_id)
        if day < 2:
            world.later(days=1)

    series = world.history.daily_play(world.server_id, ALEX, days=30)

    assert series == [(date(2026, 12, 2), 100), (date(2026, 12, 3), 400), (date(2026, 12, 4), 900)]


def test_snapshot_all_and_daily_round(world: World) -> None:
    world.play(ALEX, 100)
    world.later(minutes=1)

    world.history.snapshot_all()
    assert world.count() == 1
    world.later(minutes=1)
    world.play(ALEX, 200)
    world.later(hours=2)
    world.history.daily_round([world.server_id])  # first round for this server: taken
    assert world.count() == 2
    world.later(minutes=1)
    world.play(ALEX, 300)
    world.later(hours=2)
    world.history.daily_round([world.server_id])  # less than a day since: nothing
    assert world.count() == 2
    world.later(days=1)
    world.history.daily_round([world.server_id])
    assert world.count() == 3


def test_snapshots_deleted_with_the_server(world: World) -> None:
    world.play(ALEX, 100)
    world.later(minutes=1)
    world.history.snapshot(world.server_id)

    with world.database.session() as session:
        session.delete(session.get(Server, world.server_id))
        session.commit()

    assert world.count() == 0
    assert world.history.snapshot(world.server_id) == 0  # gone: nothing, no error
