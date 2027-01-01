"""How a running server feels: what is known, what is not, and its slowdowns (ADR 0104)."""

import os
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from minecontrol.core.paths import DataLayout
from minecontrol.db.database import Database
from minecontrol.db.engine import build_engine
from minecontrol.db.migrate import migrate_database
from minecontrol.db.models import (
    Difficulty,
    GameMode,
    Server,
    ServerSlowdown,
    ServerSoftware,
    VitalsLevel,
)
from minecontrol.services import vitals
from minecontrol.services.gc_log import FILE
from minecontrol.services.metrics import Target
from minecontrol.services.server_properties import update_properties
from minecontrol.services.vitals import Around, Missing, Reading, VitalsConfig, VitalsSampler
from support.rcon_server import FakeRcon
from support.vitals import HEAP, TICK_QUERY

# Now: the server of these tests is this program, that began before it
START = datetime.now(UTC)
UNKNOWN = "Unknown or incomplete command. See below for error\nx<--[HERE]"


class Game:
    """A server whose time and answers the test decides."""

    def __init__(self, database: Database, layout: DataLayout, server_id: str) -> None:
        self.server_id = server_id
        self.folder = layout.server_dir(server_id)
        self.database = database
        self.seconds = 0.0
        self.game_time = 1000
        self.longest = 9.5
        self.known = {"tick query", "mspt", "tps mem", "time query gametime"}
        self.frozen = False
        self.around = Around(3, ("game:Jump",))
        self.ready = True
        self.started_at = START
        self.rcon = FakeRcon(self.answer)
        self.sampler = self.sampler_of(database, layout)

    def sampler_of(self, database: Database, layout: DataLayout) -> VitalsSampler:
        return VitalsSampler(
            database,
            layout,
            lambda: [Target(self.server_id, os.getpid(), self.started_at)],
            is_ready=lambda _server_id: self.ready,
            around=lambda _server_id: self.around,
            clock=lambda: START + timedelta(seconds=self.seconds),
            monotonic=lambda: self.seconds,
        )

    def answer(self, command: str) -> str:
        if command not in self.known:
            return UNKNOWN
        if command == "tick query":
            return TICK_QUERY.replace("running normally", "frozen") if self.frozen else TICK_QUERY
        if command == "mspt":
            one = f"1,0/0,4/{self.longest:.1f}"
            return f"times (avg/min/max) from last 5s, 10s, 1m:\n {one}, {one}, {one}\n"
        if command == "tps mem":
            return HEAP
        return f"The game time is {self.game_time} tick(s)"

    def open(self, **more: str) -> None:
        values = {"rcon.port": str(self.rcon.port), "rcon.password": self.rcon.password}
        update_properties(self.folder, {"enable-rcon": "true", **values, **more})

    def goes_on(self, seconds: float = 10, ticks: int = 200) -> None:
        self.seconds += seconds
        self.game_time += ticks
        self.sampler.sample()

    def reading(self) -> Reading:
        found = self.sampler.reading(self.server_id, os.getpid())
        assert found is not None
        return found

    def slowdowns(self) -> list[ServerSlowdown]:
        with self.database.session() as session:
            return self.sampler.slowdowns(session, self.server_id)


def _server(database: Database, software: ServerSoftware = ServerSoftware.PAPER) -> str:
    with database.session() as session:
        server = Server(
            name="Essai",
            software=software,
            minecraft_version="26.1.2",
            java_major=25,
            memory_min_mb=1024,
            memory_max_mb=2048,
            port=25565,
            max_players=20,
            gamemode=GameMode.SURVIVAL,
            difficulty=Difficulty.NORMAL,
        )
        session.add(server)
        session.commit()
        return server.id


@pytest.fixture
def game(tmp_path: Path) -> Iterator[Game]:
    layout = DataLayout(tmp_path / "data")
    layout.ensure()
    revision = migrate_database(layout.database_file, layout.database_dir / "pre-migration")
    database = Database(build_engine(layout.database_file), expected_revision=revision)
    found = Game(database, layout, _server(database))
    found.folder.mkdir(parents=True)
    yield found
    found.sampler.shutdown()
    found.rcon.close()
    database.dispose()


def test_a_healthy_server(game: Game) -> None:
    game.open()
    game.sampler.sample()
    first = game.reading()
    assert first.samples[-1].tps is None  # one measure tells no speed
    game.goes_on()
    now = game.reading()
    assert now.missing is None and now.heap_missing is None
    last = now.samples[-1]
    assert (last.tps, last.average_ms, last.p95_ms, last.p99_ms) == (20.0, 6.7, 2.3, 396.4)
    assert last.longest_ms == 9.5
    assert last.heap is not None and last.heap.used == 636 * 2**20
    game.sampler.sample()  # not its turn
    assert len(game.reading().samples) == 2
    assert game.rcon.connections == 1  # each one writes a line in the console


def test_what_is_not_known_is_not_zero(game: Game) -> None:
    game.open()
    game.known = {"time query gametime"}  # an older Paper
    game.sampler.sample()
    game.goes_on()
    now = game.reading()
    last = now.samples[-1]
    assert last.tps == 20.0  # counted by MineControl
    assert (last.average_ms, last.p95_ms, last.longest_ms, last.heap) == (None,) * 4
    assert now.heap_missing is Missing.VERSION
    game.known = set()
    game.goes_on()
    assert game.reading().missing is Missing.VERSION
    assert game.reading().samples[-1].tps is None


@pytest.mark.parametrize(
    ("software", "ready", "why"),
    [
        (ServerSoftware.PAPER, False, Missing.STARTING),
        (ServerSoftware.PAPER, True, Missing.VERSION),
        (ServerSoftware.VANILLA, True, Missing.SOFTWARE),
    ],
)
def test_why_there_is_nothing(
    game: Game, software: ServerSoftware, ready: bool, why: Missing
) -> None:
    with game.database.session() as session:
        server = session.get(Server, game.server_id)
        assert server is not None
        server.software = software
        session.commit()
    game.ready = ready
    game.sampler.sample()
    now = game.reading()
    assert (now.samples, now.missing, now.heap_missing) == ([], why, why)
    assert (now.gc, now.gc_missing) == (None, Missing.NEXT_START)


def test_a_server_that_does_not_answer(game: Game, monkeypatch: pytest.MonkeyPatch) -> None:
    game.open()
    game.sampler.sample()
    game.goes_on()
    client = game.sampler.client(game.server_id, os.getpid())
    assert not isinstance(client, Missing)
    client.timeout = 0.1
    client.close()
    game.rcon.delay = 0.3
    game.goes_on(10, 0)
    now = game.reading()
    assert now.missing is Missing.NO_ANSWER
    assert now.samples[-1].tps is None  # a hole in the curve
    game.rcon.delay = 0.0
    client.timeout = 2.0
    game.goes_on(10, 200)  # 200 ticks in 20 seconds
    assert game.reading().samples[-1].tps == 10.0


def test_the_line_is_not_given_once_the_server_is_told_to_stop(game: Game) -> None:
    game.open()
    game.sampler.sample()
    assert not isinstance(game.sampler.client(game.server_id, os.getpid()), Missing)
    game.sampler.targets = list  # told to stop, before the next measure
    assert game.sampler.client(game.server_id, os.getpid()) is Missing.STOPPED


def test_a_paused_game_is_not_a_slow_one(game: Game) -> None:
    game.open(**{"pause-when-empty-seconds": "60"})
    game.sampler.sample()
    for _ in range(8):
        game.goes_on()
    game.goes_on(10, 90)  # it fell asleep meanwhile, though its ticks were short
    assert game.reading().samples[-1].tps is None
    game.goes_on(10, 0)
    assert game.reading().missing is Missing.PAUSED
    game.goes_on(10, 40)  # somebody came back
    assert game.reading().samples[-1].tps is None
    game.goes_on()
    assert game.reading().samples[-1].tps == 20.0
    assert game.slowdowns() == []


def test_a_slowdown_is_kept(game: Game) -> None:
    game.open()
    game.sampler.sample()
    game.goes_on(10, 50)  # a start is always slow
    for _ in range(6):
        game.goes_on()
    assert game.slowdowns() == []
    log = game.folder / FILE
    log.parent.mkdir()
    at = START.strftime("%Y-%m-%dT%H:%M:%S.000%z")
    log.write_text(f"[{at}] GC(1) Pause Full (x) 900M->800M(1024M) 850.5ms\n", newline="\n")

    game.longest = 1200.0
    game.goes_on(10, 150)
    game.longest = 700.0
    game.goes_on(10, 120)
    game.longest = 9.5
    game.goes_on()
    game.goes_on(10, 100)  # another one

    second, first = game.slowdowns()
    assert (first.lowest_tps, first.longest_tick_ms, first.gc_ms) == (12.0, 1200.0, 850.5)
    assert (first.players, first.during) == (3, ["game:Jump"])
    assert first.ended_at - first.started_at == timedelta(seconds=10)
    assert (second.lowest_tps, second.gc_ms) == (10.0, None)
    assert game.reading().gc_missing is None


def test_a_change_of_settings_forgets_no_slowdown(game: Game) -> None:
    game.open()
    game.sampler.configure(game.server_id, VitalsConfig(VitalsLevel.OFF))
    game.goes_on(600, 12_000)  # it started long ago
    game.sampler.configure(game.server_id, VitalsConfig())
    game.goes_on()
    game.longest = 1600.0
    game.goes_on(10, 170)
    [slowdown] = game.slowdowns()
    assert slowdown.longest_tick_ms == 1600.0


def test_a_server_warms_up_only_once(game: Game) -> None:
    game.open()
    game.sampler.sample()
    game.goes_on(70, 1400)
    game.sampler.configure(game.server_id, VitalsConfig(VitalsLevel.OFF))
    game.goes_on()
    game.sampler.configure(game.server_id, VitalsConfig())
    game.goes_on()
    game.longest = 2200.0
    game.goes_on(10, 160)
    assert [slowdown.longest_tick_ms for slowdown in game.slowdowns()] == [2200.0]


def test_a_frozen_game_is_not_a_slow_one(game: Game) -> None:
    game.open()
    game.sampler.sample()
    for _ in range(7):
        game.goes_on()
    game.frozen = True
    game.goes_on(10, 0)
    now = game.reading()
    assert (now.missing, now.samples[-1].tps, game.slowdowns()) == (None, 0.0, [])


def test_old_slowdowns_are_forgotten(game: Game, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vitals, "KEPT_SLOWDOWNS", 3)
    game.open()
    game.sampler.sample()
    game.goes_on(100, 2000)
    for _ in range(5):
        game.goes_on(10, 50)
        game.goes_on()
    assert len(game.slowdowns()) == 3
    game.goes_on(86_400 * 31, 20 * 86_400 * 31)
    game.goes_on(10, 50)
    assert len(game.slowdowns()) == 1


def test_the_settings_are_kept_and_followed(game: Game) -> None:
    game.open()
    game.sampler.configure(game.server_id, VitalsConfig(VitalsLevel.OFF, 30, 15.0, 1000))
    game.goes_on()
    assert game.sampler.reading(game.server_id, os.getpid()) is None
    assert game.rcon.asked == []
    again = VitalsSampler(
        game.database, game.sampler.layout, list, is_ready=lambda _server_id: True
    )
    assert again.config(game.server_id) == VitalsConfig(VitalsLevel.OFF, 30, 15.0, 1000)


def test_another_run_starts_again(game: Game) -> None:
    game.open()
    game.sampler.sample()
    assert game.sampler.reading(game.server_id, os.getpid() + 1) is None
    game.sampler.targets = list  # it stopped
    game.sampler.sample()
    assert game.sampler.reading(game.server_id, os.getpid()) is None
