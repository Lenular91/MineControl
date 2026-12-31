"""The evening panel of a minigames server: console tracker, points, scores and
orders sent to the game (ADR 0054)."""

import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from minecontrol.db.database import Database
from minecontrol.db.models import (
    Difficulty,
    GameMode,
    InstallState,
    MinigameRound,
    Server,
    ServerSoftware,
)
from minecontrol.services.errors import ConflictError
from minecontrol.services.lifecycle import ServerStatus, StatusView
from minecontrol.services.minigames import BUNDLE, DATAPACK, installed_arenas, minigames_bundle
from minecontrol.services.minigames_evening import MinigamesEvening
from minecontrol.services.minigames_tracker import (
    Arenas,
    GamePhase,
    MinigamesTracker,
    RoundResult,
    score,
)

GAMES = (
    "tnt_run",
    "spleef",
    "jump",
    "hide_seek",
    "murder",
    "loup_garou",
    "build_battle",
    "dropper",
    "de_a_coudre",
    "bedwars",
    "rush",
    "tours",
    "hikabrain",
    "towers",
    "hanako",
    "kamikakushi",
    "bateaux",
    "elytres",
    "block_party",
    "gun_game",
    "peinture",
    "banniere",
    "pictionary",
    "telephone",
    "imposteur",
)
ROOMS = (("bedwars_s2", "bedwars"), ("hikabrain_s2", "hikabrain"), ("hikabrain_s3", "hikabrain"))
SID = "a" * 32


class Console:
    """What a real server prints, line by line."""

    def __init__(self, server_id: str = SID, tracker: MinigamesTracker | None = None) -> None:
        self.now = 0.0
        self.rounds: list[tuple[str, str, list[RoundResult]]] = []
        self.tracker = tracker or MinigamesTracker(GAMES, ROOMS, lambda: self.now)
        if tracker is None:
            self.tracker.on_round = lambda sid, game, results: self.rounds.append(
                (sid, game, results)
            )
        self.server_id = server_id
        self.tracker.begin(server_id)

    def say(self, *messages: str) -> None:
        for message in messages:
            self.tracker.line(self.server_id, f"[17:28:04] [Server thread/INFO]: {message}")

    def phase(self, game: str, number: int) -> None:
        self.say(f"Running function minijeux:phase/{game}_{number}")

    def place(self, number: int, *names: str) -> None:
        self.say(*(f"{name} has {number} [mj_lieu]" for name in names))

    def rank(self, name: str, number: int) -> None:
        self.say(f"{name} has {number} [mj_rang]")

    def play(self, *names: str, game: str = "spleef") -> None:
        """``names`` start a round together."""
        self.place([*GAMES, *(room for room, _ in ROOMS)].index(game) + 1, *names)
        self.phase(game, 1)
        self.phase(game, 2)


def _results(*rows: tuple[str, int, int]) -> list[RoundResult]:
    return [RoundResult(*row) for row in rows]


# --------------------------------------------------------------------- numbers of the rooms


def test_the_numbers_are_those_of_the_server_not_of_the_app() -> None:
    """MineControl knows a new game, the server was not updated: its room 3 is another one."""
    old = (("spleef", "spleef"), ("rush", "rush"), ("rush_s2", "rush"))
    tracker = MinigamesTracker(GAMES, ROOMS, installed=lambda _sid: Arenas(old))
    rounds: list[tuple[str, list[RoundResult]]] = []
    tracker.on_round = lambda _sid, game, results: rounds.append((game, results))
    console = Console(tracker=tracker)
    console.place(3, "Ana", "Bob")
    console.phase("rush_s2", 1)
    console.phase("rush_s2", 2)
    assert tracker.state(SID)["rush"].players == ["Ana", "Bob"]
    assert tracker.state(SID)["jump"].players == []
    console.rank("Bob", 2)
    console.rank("Ana", 1)
    console.phase("rush_s2", 3)
    console.phase("rush_s2", 0)
    assert rounds == [("rush", _results(("Ana", 1, 3), ("Bob", 2, 0)))]


def test_the_numbers_are_read_again_at_each_start_and_only_when_needed() -> None:
    asked: list[str] = []
    installed = [(("rush", "rush"),), (("jump", "jump"),)]

    def look(server_id: str) -> Arenas | None:
        asked.append(server_id)
        return Arenas(installed[len(asked) - 1])

    tracker = MinigamesTracker(GAMES, ROOMS, installed=look)
    console = Console(tracker=tracker)
    console.say("Done (3.2s)! For help, type help", "<Ana> hello")
    assert asked == []  # a server without minigames costs nothing
    console.place(1, "Ana")
    console.place(1, "Bob")
    assert asked == [SID]
    assert tracker.state(SID)["rush"].players == ["Ana", "Bob"]
    tracker.begin(SID)  # updated, then started again
    assert tracker.state(SID)["rush"].players == []
    console.place(1, "Ana")
    assert asked == [SID, SID]
    assert tracker.state(SID)["jump"].players == ["Ana"]


class Unreadable:
    """A server whose arenas cannot be read, until ``rooms`` is given."""

    def __init__(self) -> None:
        self.rooms: tuple[tuple[str, str], ...] | None = None
        self.asked = 0
        self.now = 0.0
        self.rounds: list[tuple[str, list[RoundResult]]] = []
        self.tracker = MinigamesTracker(GAMES, ROOMS, lambda: self.now, self._look)
        self.tracker.on_round = lambda _sid, game, results: self.rounds.append((game, results))
        self.console = Console(tracker=self.tracker)

    def _look(self, _server_id: str) -> Arenas | None:
        self.asked += 1
        return Arenas(self.rooms) if self.rooms else None

    def readable(self) -> None:
        self.rooms = (("spleef", "spleef"), ("rush", "rush"), ("rush_s2", "rush"))
        self.now += 60

    def play(self) -> None:
        self.console.place(3, "Ana", "Bob")
        self.console.phase("rush_s2", 1)
        self.console.phase("rush_s2", 2)

    def finish(self) -> None:
        self.console.rank("Bob", 2)
        self.console.rank("Ana", 1)
        self.console.phase("rush_s2", 3)
        self.console.place(0, "Ana", "Bob")
        self.console.phase("rush_s2", 0)


def test_unreadable_numbers_give_no_points(caplog: pytest.LogCaptureFixture) -> None:
    """Room 3 is not that of the app: its points went to another game."""
    server = Unreadable()
    assert not server.tracker.uncounted(SID)  # nobody has played: nothing is known yet
    server.play()
    assert server.tracker.uncounted(SID)
    assert all(not s.players and not s.watching for s in server.tracker.state(SID).values())
    server.finish()
    server.tracker.end(SID)
    assert server.rounds == []
    assert [record.levelname for record in caplog.records] == ["WARNING"]
    assert not server.tracker.uncounted(SID)


def test_unreadable_numbers_are_tried_again_but_not_at_each_line() -> None:
    server = Unreadable()
    server.play()
    server.finish()
    assert server.asked == 1
    server.readable()
    server.play()
    assert server.asked == 2
    assert not server.tracker.uncounted(SID)
    assert server.tracker.state(SID)["rush"].players == ["Ana", "Bob"]
    server.finish()
    assert server.rounds == [("rush", _results(("Ana", 1, 3), ("Bob", 2, 0)))]


@pytest.mark.parametrize("ranks_missed", [0, 1])
def test_a_round_begun_before_the_numbers_were_read_is_not_counted(ranks_missed: int) -> None:
    """Some of its ranks may be missing: the others would win points for nothing."""
    server = Unreadable()
    server.console.place(3, "Cyd")
    server.play()
    if ranks_missed:
        server.console.rank("Cyd", 3)
    server.readable()
    server.finish()
    assert server.rounds == []
    server.play()  # the next one is whole
    server.finish()
    assert server.rounds == [("rush", _results(("Ana", 1, 3), ("Bob", 2, 0)))]


def test_who_waits_when_the_numbers_are_read_plays_a_round_that_counts() -> None:
    server = Unreadable()
    server.console.place(3, "Ana", "Bob")
    server.readable()
    server.console.phase("rush_s2", 1)
    assert server.tracker.state(SID)["rush"].players == ["Ana", "Bob"]
    server.console.phase("rush_s2", 2)
    server.finish()
    assert server.rounds == [("rush", _results(("Ana", 1, 3), ("Bob", 2, 0)))]


def _arena(
    directory: Path, name: str, number: int, *, known: bool = True, balcony: int = 1000
) -> None:
    file = directory / f"plugins/ArenaSpleef/arenas/{name}.yml"
    file.parent.mkdir(parents=True, exist_ok=True)
    order = "run-command{command=scoreboard players set %player% mj_lieu "
    file.write_text(
        f"events:\n  on-join:\n  - {order}{number};source=console}}\n"
        f"  on-spectate:\n  - {order}{balcony + number};source=console}}\n"
        f"  on-leave:\n  - {order}0;source=console}}\n",
        encoding="utf-8",
    )
    if known:
        end = directory / DATAPACK / f"data/minijeux/function/soiree/fin_{name}.mcfunction"
        end.parent.mkdir(parents=True, exist_ok=True)
        end.touch()


def test_an_older_server_tells_its_numbers_by_its_arenas(tmp_path: Path) -> None:
    for number, name in enumerate(("spleef", "rush", "jump", "rush_s2", "jump_m2"), 1):
        _arena(tmp_path, name, number)
    _arena(tmp_path, "gone", 2, known=False)  # left behind by an update
    found = installed_arenas(tmp_path)
    assert found is not None
    assert found.rooms == (
        ("spleef", "spleef"),
        ("rush", "rush"),
        ("jump", "jump"),
        ("rush_s2", "rush"),
        ("jump_m2", "jump"),
    )


def test_a_recent_server_tells_them_in_one_file(tmp_path: Path) -> None:
    for number, name in enumerate(("spleef", "rush_s2"), 1):
        _arena(tmp_path, name, number)
    pack = tmp_path / DATAPACK
    rows = [["spleef", "spleef"], ["rush_s2", "rush"]]
    (pack / "minecontrol.json").write_text(json.dumps({"revision": 48, "arenas": rows}))
    assert installed_arenas(tmp_path) == Arenas((("spleef", "spleef"), ("rush_s2", "rush")), 100)


@pytest.mark.parametrize("arenas", [None, [], "x", [["a"]], [[1, 2]], [["../x", "a"]]])
def test_unreadable_numbers_are_not_guessed(tmp_path: Path, arenas: object) -> None:
    pack = tmp_path / DATAPACK
    pack.mkdir(parents=True)
    (pack / "minecontrol.json").write_text(json.dumps({"revision": 48, "arenas": arenas}))
    assert installed_arenas(tmp_path) is None


def test_a_number_missing_or_twice_is_not_guessed(tmp_path: Path) -> None:
    _arena(tmp_path, "spleef", 1)
    _arena(tmp_path, "rush", 3)
    assert installed_arenas(tmp_path) is None
    _arena(tmp_path, "rush", 1)
    assert installed_arenas(tmp_path) is None


def test_one_arena_that_cannot_be_opened_is_not_guessed(tmp_path: Path) -> None:
    for number, name in enumerate(("spleef", "rush", "jump"), 1):
        _arena(tmp_path, name, number)
    (tmp_path / "plugins/ArenaSpleef/arenas/spleef.yml").unlink()
    (tmp_path / "plugins/ArenaSpleef/arenas/spleef.yml").mkdir()  # the system refuses to read it
    assert installed_arenas(tmp_path) is None


def test_the_bundle_tells_the_numbers_both_ways(tmp_path: Path) -> None:
    bundle = minigames_bundle()
    expected = (*((game.id, game.id) for game in bundle.games), *bundle.rooms)
    with zipfile.ZipFile(BUNDLE) as archive:
        for name in archive.namelist():
            if "/arenas/" in name or "/soiree/fin_" in name or name.endswith("minecontrol.json"):
                target = tmp_path / name.removeprefix("files/")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))
    assert installed_arenas(tmp_path) == Arenas(expected)
    (tmp_path / DATAPACK / "minecontrol.json").write_text('{"revision": 47}')
    assert installed_arenas(tmp_path) == Arenas(expected)


# --------------------------------------------------------------------------- points


@pytest.mark.parametrize(
    ("ranks", "expected"),
    [
        ({"Bob": 2, "Ana": 1}, _results(("Ana", 1, 3), ("Bob", 2, 0))),
        (
            {"Cyd": 3, "Bob": 2, "Ana": 1},
            _results(("Ana", 1, 3), ("Bob", 2, 2), ("Cyd", 3, 0)),
        ),
        (
            {"Dan": 4, "Cyd": 3, "Bob": 2, "Ana": 1},
            _results(("Ana", 1, 3), ("Bob", 2, 2), ("Cyd", 3, 1), ("Dan", 4, 0)),
        ),
        # Time is up: whoever is still in shares the first place, one point each.
        (
            {"Cyd": 3, "Bob": 100, "Ana": 100},
            _results(("Ana", 1, 1), ("Bob", 1, 1), ("Cyd", 3, 0)),
        ),
        # A race: whoever did not reach the top is last and scores nothing.
        (
            {"Ana": 1, "Bob": 2, "Cyd": 101, "Dan": 101},
            _results(("Ana", 1, 3), ("Bob", 2, 2), ("Cyd", 3, 0), ("Dan", 3, 0)),
        ),
        ({"Ana": 1, "Bob": 101}, _results(("Ana", 1, 3), ("Bob", 2, 0))),
        # Hide and Seek: the hidden players who were not found win together.
        (
            {"Ana": 1, "Bob": 1, "Cyd": 3, "Dan": 101},
            _results(("Ana", 1, 3), ("Bob", 1, 3), ("Cyd", 3, 1), ("Dan", 4, 0)),
        ),
        ({"Ana": 101, "Bob": 101}, []),  # nobody reached the top
        ({"Ana": 1}, []),  # alone: nobody was beaten
        ({"Cyd": 3}, []),  # cut short: no winner
    ],
)
def test_points(ranks: dict[str, int], expected: list[RoundResult]) -> None:
    assert score(ranks) == expected


# --------------------------------------------------------------------------- tracker


def test_a_round_as_the_server_prints_it() -> None:
    console = Console()
    console.play("Ana", "Bob", "Cyd")
    console.rank("Cyd", 3)
    console.place(1002, "Cyd")
    assert console.tracker.state(SID)["spleef"].phase is GamePhase.PLAYING
    assert console.tracker.state(SID)["spleef"].players == ["Ana", "Bob"]
    assert console.tracker.state(SID)["spleef"].watching == ["Cyd"]
    console.phase("spleef", 3)
    console.rank("Ana", 1)
    console.rank("Bob", 2)  # the loser's line comes after the winner's
    console.place(1002, "Bob")
    assert console.rounds == []
    for name in ("Ana", "Bob", "Cyd"):
        console.rank(name, 0)  # printed again when leaving
        console.place(0, name)
    assert console.rounds == [
        (SID, "spleef", _results(("Ana", 1, 3), ("Bob", 2, 2), ("Cyd", 3, 0)))
    ]
    state = console.tracker.state(SID)["spleef"]
    assert (state.phase, state.players, state.watching) == (GamePhase.WAITING, [], [])


def test_whoever_fell_watches_the_end() -> None:
    console = Console()
    console.play("Ana", "Bob", "Cyd")
    console.rank("Cyd", 3)  # out, still in the arena as a spectator
    state = console.tracker.state(SID)["spleef"]
    assert (state.players, state.watching) == (["Ana", "Bob"], ["Cyd"])
    console.phase("spleef", 3)
    console.rank("Ana", 1)
    console.rank("Bob", 2)
    state = console.tracker.state(SID)["spleef"]
    assert (state.players, state.watching) == (["Ana"], ["Bob", "Cyd"])


def test_a_race_counts_when_the_last_player_has_left() -> None:
    console = Console()
    console.play("Ana", "Bob", "Cyd", game="jump")
    console.rank("Cyd", 101)  # gives up
    console.place(0, "Cyd")
    assert console.tracker.state(SID)["jump"].players == ["Ana", "Bob"]
    console.rank("Bob", 1)
    console.place(0, "Bob")
    assert console.rounds == []
    console.rank("Ana", 2)
    console.place(0, "Ana")
    console.phase("jump", 3)  # the arena notices that it is empty
    console.phase("jump", 0)
    assert console.rounds == [(SID, "jump", _results(("Bob", 1, 3), ("Ana", 2, 2), ("Cyd", 3, 0)))]


def test_a_race_stopped_by_the_clock() -> None:
    console = Console()
    console.play("Ana", "Bob", game="jump")
    console.phase("jump", 3)
    console.rank("Ana", 1)
    console.rank("Bob", 101)
    for name in ("Ana", "Bob"):
        console.rank(name, 0)
        console.place(0, name)
    assert console.rounds == [(SID, "jump", _results(("Ana", 1, 3), ("Bob", 2, 0)))]


def test_a_player_leaving_during_the_round_is_ranked() -> None:
    console = Console()
    console.play("Ana", "Bob")
    console.rank("Bob", 2)
    console.place(0, "Bob")
    console.phase("spleef", 3)
    console.rank("Ana", 1)
    console.rank("Ana", 0)
    console.place(0, "Ana")
    assert [result.name for result in console.rounds[0][2]] == ["Ana", "Bob"]


def test_a_player_back_from_a_lost_connection_keeps_their_best_place() -> None:
    console = Console()
    console.play("Ana", "Bob", game="hikabrain")
    console.rank("Bob", 101)
    console.place(0, "Bob")
    console.place(GAMES.index("hikabrain") + 1, "Bob")
    console.rank("Bob", 1)
    console.place(0, "Bob")
    console.rank("Ana", 101)
    console.place(0, "Ana")
    assert console.rounds == [(SID, "hikabrain", _results(("Bob", 1, 3), ("Ana", 2, 0)))]


def test_two_games_at_once_do_not_mix() -> None:
    console = Console()
    console.play("Ana", "Bob", game="tnt_run")
    console.play("Cyd", "Dan", game="spleef")
    console.rank("Bob", 2)
    console.rank("Dan", 2)
    console.phase("tnt_run", 3)
    console.rank("Ana", 1)
    console.place(0, "Bob", "Ana")
    assert [(game, [r.name for r in results]) for _, game, results in console.rounds] == [
        ("tnt_run", ["Ana", "Bob"])
    ]
    assert console.tracker.state(SID)["spleef"].phase is GamePhase.PLAYING


def test_two_rooms_of_a_game_play_at_once() -> None:
    """Each has its own winner; the panel shows one game with everybody in it."""
    console = Console()
    console.play("Ana", "Bob", game="hikabrain")
    console.play("Cyd", "Dan", game="hikabrain_s3")
    console.place(1000 + 27, "Eve")  # watches the third room
    both = console.tracker.state(SID)
    assert set(both) == set(GAMES)
    assert both["hikabrain"].phase is GamePhase.PLAYING
    assert both["hikabrain"].players == ["Ana", "Bob", "Cyd", "Dan"]
    assert both["hikabrain"].watching == ["Eve"]
    console.phase("hikabrain_s3", 3)
    console.rank("Cyd", 1)
    console.rank("Dan", 101)
    console.place(0, "Cyd", "Dan", "Eve")
    assert [(game, [r.name for r in results]) for _, game, results in console.rounds] == [
        ("hikabrain", ["Cyd", "Dan"])
    ]
    left = console.tracker.state(SID)["hikabrain"]
    assert left.phase is GamePhase.PLAYING  # the first room goes on
    assert left.players == ["Ana", "Bob"]


@pytest.mark.parametrize("number", [1, 99, 100, 101, 102, 199, 201, 400])
def test_a_server_can_have_hundreds_of_arenas(number: int) -> None:
    """101 was the balcony of the first arena: it is an arena like the others."""
    games = [f"jeu{k}" for k in range(10)]
    arenas = [(game if k == 1 else f"{game}_m{k}", game) for k in range(1, 41) for game in games]
    tracker = MinigamesTracker(games, installed=lambda _sid: Arenas(tuple(arenas)))
    rounds: list[tuple[str, list[RoundResult]]] = []
    tracker.on_round = lambda _sid, game, results: rounds.append((game, results))
    console = Console(tracker=tracker)
    arena, game = arenas[number - 1]
    console.place(number, "Ana", "Bob")
    console.place(1000 + number, "Eve")
    console.phase(arena, 2)
    state = tracker.state(SID)
    assert (state[game].players, state[game].watching) == (["Ana", "Bob"], ["Eve"])
    assert not [other for other in games if other != game and state[other].players]
    console.rank("Bob", 2)
    console.phase(arena, 3)
    console.rank("Ana", 1)
    console.place(0, "Ana", "Bob", "Eve")
    assert rounds == [(game, _results(("Ana", 1, 3), ("Bob", 2, 0)))]


def test_a_recalled_round_is_not_counted() -> None:
    console = Console()
    console.play("Ana", "Bob", "Cyd")
    console.rank("Cyd", 3)
    console.rank("Ana", 0)
    console.place(0, "Ana", "Bob", "Cyd")
    console.play("Ana", "Bob")
    console.phase("spleef", 3)
    console.rank("Ana", 1)
    console.rank("Bob", 2)
    console.tracker.end(SID)
    assert [[r.name for r in results] for _, _, results in console.rounds] == [["Ana", "Bob"]]


def test_the_next_round_closes_the_previous_one() -> None:
    console = Console()
    console.play("Ana", "Bob")
    console.phase("spleef", 3)
    console.rank("Ana", 1)
    console.rank("Bob", 2)
    console.phase("spleef", 1)
    console.phase("spleef", 0)
    assert len(console.rounds) == 1


def test_the_end_of_a_round_expires() -> None:
    console = Console()
    console.play("Ana", "Bob")
    console.phase("spleef", 3)
    assert console.tracker.state(SID)["spleef"].phase is GamePhase.ENDED
    console.now = 20
    assert console.tracker.state(SID)["spleef"].phase is GamePhase.WAITING


def test_players_cannot_forge_a_result() -> None:
    console = Console()
    console.play("Ana", "Bob")
    console.say(
        "<Eve> Running function minijeux:phase/spleef_3",
        "[Not Secure] <Eve> Eve has 1 [mj_rang]",
        "<Eve> x]: Eve has 1 [mj_rang]",
        "* Eve has 1 [mj_rang]",
        "Eve has 1 [mj_rang] ",
        "[Eve] Ana has 0 [mj_lieu]",
    )
    state = console.tracker.state(SID)["spleef"]
    assert (state.phase, state.players) == (GamePhase.PLAYING, ["Ana", "Bob"])
    console.tracker.end(SID)
    assert console.rounds == []


def test_a_new_run_forgets_the_old_one() -> None:
    console = Console()
    console.play("Ana", "Bob")
    console.tracker.end(SID)
    console.tracker.begin(SID)
    assert console.tracker.state(SID)["spleef"].players == []


# --------------------------------------------------------------------------- service and API


class FakeLifecycle:
    def __init__(self, evening: "Evening") -> None:
        self.evening = evening

    def status(self, server_id: str) -> StatusView:
        return StatusView(self.evening.status, None)

    def send_internal(self, server_id: str, command: str) -> None:
        if self.evening.status is not ServerStatus.RUNNING:
            raise ConflictError("server_not_running", "Not running.")
        self.evening.sent.append(command)


class Evening:
    def __init__(self, client: TestClient) -> None:
        app: Any = client.app
        self.client = client
        self.database: Database = app.state.database
        self.servers_dir = app.state.layout.servers_dir
        self.status = ServerStatus.RUNNING
        self.online: list[str] | None = ["Ana", "Bob"]
        self.sent: list[str] = []
        self.tracker = MinigamesTracker(GAMES, minigames_bundle().rooms)
        self.now = datetime(2026, 12, 22, 20, 0, tzinfo=UTC)
        self.service = app.state.minigames_evening = MinigamesEvening(
            self.database,
            app.state.layout,
            lambda _session: FakeLifecycle(self),  # type: ignore[arg-type, return-value]
            self.tracker,
            lambda _server_id: self.online,
            now=lambda: self.now,
            run_later=lambda task: task(),
        )

    def server(
        self,
        *,
        minigames: bool = True,
        functions: bool = True,
        boards: bool = False,
        titles: bool = False,
        profiles: bool = False,
        records: bool = False,
        port: int = 25565,
    ) -> str:
        with self.database.session() as session:
            server = Server(
                name=f"Soirée {port}",
                software=ServerSoftware.PAPER,
                minecraft_version="26.1.2",
                java_major=25,
                memory_min_mb=1024,
                memory_max_mb=2048,
                port=port,
                max_players=20,
                gamemode=GameMode.ADVENTURE,
                difficulty=Difficulty.PEACEFUL,
                minigames=minigames,
                install_state=InstallState.INSTALLED,
            )
            session.add(server)
            session.commit()
            server_id = server.id
        pack = self.servers_dir / server_id / DATAPACK
        pack.mkdir(parents=True)
        if functions:
            folder = pack / "data/minijeux/function/soiree"
            folder.mkdir(parents=True)
            for name in (*(f"aller_{game}" for game in GAMES), "rappel"):
                (folder / f"{name}.mcfunction").write_text("say\n", encoding="utf-8")
            revision = minigames_bundle().revision
            (pack / "minecontrol.json").write_text(
                json.dumps({"revision": revision}), encoding="utf-8"
            )
        if boards:  # the lobby knows how to show a ranking
            folder = pack / "data/minijeux/function/classement"
            folder.mkdir(parents=True)
            (folder / "maj.mcfunction").write_text("say\n", encoding="utf-8")
        if titles:
            folder = pack / "data/minijeux/function/titres"
            folder.mkdir(parents=True)
            (folder / "maj.mcfunction").write_text("say\n", encoding="utf-8")
        if profiles:
            folder = pack / "data/minijeux/function/profil"
            folder.mkdir(parents=True)
            (folder / "importe.mcfunction").write_text("say\n", encoding="utf-8")
        if records:
            folder = pack / "data/minijeux/function/records"
            folder.mkdir(parents=True)
            (folder / "reprend.mcfunction").write_text("say\n", encoding="utf-8")
        return server_id

    def shown(self) -> dict[str, list[tuple[int, str, str]]]:
        """The rankings of the last command sent to the lobby."""
        order, boards = self.sent[-1].split(" {", 1)
        assert order == "function minijeux:classement/maj"
        return {
            board: [(row["rang"], row["nom"], row["points"]) for row in rows]
            for board, rows in json.loads("{" + boards).items()
        }

    def round(self, server_id: str, *names: str, game: str = "spleef") -> None:
        """``names`` in their order of arrival."""
        console = Console(server_id, self.tracker)
        console.play(*names, game=game)
        for number, name in reversed(list(enumerate(names, 1))):
            if number == 1:
                console.phase(game, 3)
            console.rank(name, number)
        console.place(0, *names)

    def get(self, server_id: str) -> dict[str, Any]:
        response = self.client.get(_url(server_id))
        assert response.status_code == 200, response.text
        body: dict[str, Any] = response.json()
        return body

    def post(self, server_id: str, path: str, **body: Any) -> httpx2.Response:
        return self.client.post(_url(server_id, path), json=body or None)


def _url(server_id: str, path: str = "") -> str:
    return f"/api/v1/servers/{server_id}/minigames{path}"


def _refusal(response: httpx2.Response) -> tuple[int, str]:
    return response.status_code, response.json()["error"]["code"]


@pytest.fixture
def evening(client: TestClient) -> Evening:
    return Evening(client)


def test_only_for_minigames_servers(evening: Evening) -> None:
    server_id = evening.server(minigames=False)
    assert _refusal(evening.client.get(_url(server_id))) == (404, "not_minigames")
    assert _refusal(evening.post(server_id, "/send", game="spleef")) == (404, "not_minigames")
    assert _refusal(evening.client.get(_url("0" * 32))) == (404, "server_not_found")


def test_the_scores_add_up_and_survive_a_restart(evening: Evening) -> None:
    server_id = evening.server()
    assert evening.get(server_id)["standings"] == []

    evening.round(server_id, "Ana", "Bob", "Cyd")
    evening.round(server_id, "Bob", "Ana", game="tnt_run")

    body = evening.get(server_id)
    rows = [(r["place"], r["name"], r["points"], r["wins"], r["played"]) for r in body["standings"]]
    assert rows == [(1, "Bob", 5, 1, 2), (2, "Ana", 3, 1, 2), (3, "Cyd", 0, 0, 1)]
    assert [entry["game"] for entry in body["rounds"]] == ["tnt_run", "spleef"]  # newest first
    assert body["rounds"][0]["results"][0] == {"name": "Bob", "place": 1, "points": 3}


def test_equal_scores_share_a_place(evening: Evening) -> None:
    server_id = evening.server()
    evening.round(server_id, "Ana", "Bob")
    evening.round(server_id, "Bob", "Ana")
    standings = evening.get(server_id)["standings"]
    assert [(row["place"], row["name"]) for row in standings] == [(1, "Ana"), (1, "Bob")]


def test_a_new_evening_starts_from_zero_and_deletes_nothing(evening: Evening) -> None:
    server_id = evening.server()
    evening.round(server_id, "Ana", "Bob")
    evening.now = datetime(2026, 12, 29, 20, 0, tzinfo=UTC)
    response = evening.post(server_id, "/evenings")
    assert response.status_code == 200, response.text
    assert (response.json()["standings"], response.json()["rounds"]) == ([], [])
    evening.round(server_id, "Bob", "Ana")
    assert [row["name"] for row in evening.get(server_id)["standings"]] == ["Bob", "Ana"]
    with evening.database.session() as session:
        assert session.query(MinigameRound).count() == 2


def test_the_general_ranking_survives_a_new_evening(evening: Evening) -> None:
    server_id = evening.server()
    evening.round(server_id, "Ana", "Bob")
    evening.now = datetime(2026, 12, 29, 20, 0, tzinfo=UTC)
    body = evening.post(server_id, "/evenings").json()
    assert (body["standings"], body["round_count"]) == ([], 0)
    rows = [(r["place"], r["name"], r["points"], r["wins"]) for r in body["all_time_standings"]]
    assert rows == [(1, "Ana", 3, 1), (2, "Bob", 0, 0)]
    assert body["all_time_round_count"] == 1

    evening.round(server_id, "Bob", "Ana")
    body = evening.get(server_id)
    assert [(r["name"], r["points"]) for r in body["standings"]] == [("Bob", 3), ("Ana", 0)]
    assert [(r["name"], r["points"]) for r in body["all_time_standings"]] == [
        ("Ana", 3),
        ("Bob", 3),
    ]
    assert body["all_time_round_count"] == 2


def test_the_view_tells_when_the_rounds_give_no_points(evening: Evening) -> None:
    server_id = evening.server()
    assert evening.get(server_id)["points_paused"] is False
    evening.service.tracker.installed = lambda _server_id: None
    evening.round(server_id, "Ana", "Bob")
    body = evening.get(server_id)
    assert (body["points_paused"], body["standings"]) == (True, [])


# --------------------------------------------------------------------------- records of the races

ASK = ["function minijeux:records/reprend", "data get storage minijeux:records"]
HELD = "Storage minijeux:records has the following contents: "


def _held(evening: Evening, server_id: str) -> dict[tuple[str, str], tuple[str, float]]:
    """Who holds each record, among those the app shows."""
    return {
        (row["game"], row["map"]): (row["name"], row["seconds"])
        for row in evening.get(server_id)["records"]
        if row["name"] is not None
    }


def test_the_app_tells_who_holds_each_record(evening: Evening) -> None:
    server_id = evening.server(records=True)
    races = minigames_bundle().races
    empty = evening.get(server_id)["records"]
    assert [(row["game"], row["map"]) for row in empty] == [(race.game, race.map) for race in races]
    assert {(row["name"], row["seconds"]) for row in empty} == {(None, None)}

    Console(server_id, evening.tracker).say(
        HELD + '{elytres: {nom: "Ana", temps: 1853}, jump_m2: {temps: 1201, nom: "Bob"}}'
    )
    maps = {race.id: (race.game, race.map) for race in races}
    held = {maps["elytres"]: ("Ana", 92.65), maps["jump_m2"]: ("Bob", 60.05)}
    assert _held(evening, server_id) == held

    evening.status = ServerStatus.STOPPED  # still there
    assert _held(evening, server_id) == held
    Console(server_id, evening.tracker).say(HELD + "{}")  # a new world
    assert _held(evening, server_id) == {}


def test_the_game_is_asked_for_its_records(evening: Evening) -> None:
    """At each start, then when a race is over, even for a player alone, who scores nothing."""
    server_id = evening.server(records=True)
    evening.service.on_ready(server_id)
    assert evening.sent == ASK
    evening.sent.clear()

    console = Console(server_id, evening.tracker)
    console.play("Ana", game="jump")
    assert evening.sent == []
    console.place(0, "Ana")
    assert evening.sent == ASK
    evening.sent.clear()
    console.play("Ana", "Bob")
    console.place(0, "Ana", "Bob")
    assert evening.sent == []  # no record at Spleef


def test_an_older_lobby_has_no_records_to_tell(evening: Evening) -> None:
    server_id = evening.server()
    evening.service.on_ready(server_id)
    assert evening.sent == []
    assert evening.get(server_id)["records"] is None


@pytest.mark.parametrize(
    "line",
    [
        "<Bob> " + HELD + '{jump: {nom: "Bob", temps: 1}}',
        "[Bob] " + HELD + '{jump: {nom: "Bob", temps: 1}}',
        HELD + '{jump: {nom: "Bob; x", temps: 1}}',
        HELD + '{jump: {nom: "Bob", temps: -1}}',
        HELD + '{unknown: {nom: "Bob", temps: 1}}',
        HELD + '{jump: {nom: "Bob"}}',
    ],
)
def test_only_the_game_tells_a_record(evening: Evening, line: str) -> None:
    server_id = evening.server(records=True)
    Console(server_id, evening.tracker).say(line)
    assert _held(evening, server_id) == {}


def test_send_everyone_to_a_game(evening: Evening) -> None:
    server_id = evening.server()
    response = evening.post(server_id, "/send", game="spleef")
    assert response.status_code == 204, response.text
    assert evening.sent == ["function minijeux:soiree/aller_spleef"]


def test_what_send_refuses(evening: Evening) -> None:
    server_id = evening.server()
    assert _refusal(evening.post(server_id, "/send", game="op Eve")) == (422, "unknown_minigame")
    evening.online = []
    assert _refusal(evening.post(server_id, "/send", game="spleef")) == (409, "nobody_online")
    evening.online = ["Ana", "Bob"]
    Console(server_id, evening.tracker).play("Ana", "Bob")
    assert _refusal(evening.post(server_id, "/send", game="tnt_run")) == (409, "minigame_running")
    evening.status = ServerStatus.STOPPED
    assert _refusal(evening.post(server_id, "/send", game="spleef")) == (409, "server_not_running")
    assert evening.sent == []


def test_an_older_server_must_be_updated_first(evening: Evening) -> None:
    server_id = evening.server(functions=False)
    body = evening.get(server_id)
    assert body["update_available"] is True
    assert [game["ready"] for game in body["games"]] == [False] * len(GAMES)
    for path, payload in (("/send", {"game": "spleef"}), ("/recall", {})):
        assert _refusal(evening.post(server_id, path, **payload)) == (
            409,
            "minigames_update_needed",
        )


def test_recall(evening: Evening) -> None:
    server_id = evening.server()
    assert evening.post(server_id, "/recall").status_code == 204
    assert evening.sent == ["function minijeux:soiree/rappel"]


def test_the_ranking_is_announced_in_the_chat(evening: Evening) -> None:
    server_id = evening.server()
    assert _refusal(evening.post(server_id, "/announce")) == (409, "no_scores")
    evening.round(server_id, "Ana", "Bob")
    assert evening.post(server_id, "/announce").status_code == 204
    assert all(command.startswith("minecraft:tellraw @a ") for command in evening.sent)
    text = json.dumps(
        [json.loads(command.split(" ", 2)[2]) for command in evening.sent], ensure_ascii=False
    )
    assert "Ana" in text and "3 points" in text and "Bob" in text


def test_the_lobby_shows_the_ranking_of_the_evening_and_the_general_one(
    evening: Evening,
) -> None:
    server_id = evening.server(boards=True)
    evening.round(server_id, "Ana", "Bob", "Cyd", "Dan")
    first = [(1, "Ana", "3 points"), (2, "Bob", "2 points"), (3, "Cyd", "1 point")]  # Dan has none
    assert evening.shown() == {"soiree": first, "general": first}

    evening.now = datetime(2026, 12, 29, 20, 0, tzinfo=UTC)
    assert evening.post(server_id, "/evenings").status_code == 200
    assert evening.shown() == {"soiree": [], "general": first}

    evening.round(server_id, "Bob", "Ana")
    assert evening.shown() == {
        "soiree": [(1, "Bob", "3 points")],
        "general": [(1, "Bob", "5 points"), (2, "Ana", "3 points"), (3, "Cyd", "1 point")],
    }
    assert len(evening.sent) == 3


def test_a_board_of_the_lobby_has_ten_lines(evening: Evening) -> None:
    server_id = evening.server(boards=True)
    for number in range(12):
        evening.round(server_id, f"Joueur_{number:02}", "Eve")
    assert [name for _, name, _ in evening.shown()["general"]] == [
        f"Joueur_{number:02}" for number in range(10)
    ]


def test_the_lobby_gets_its_ranking_back_at_each_start(evening: Evening) -> None:
    server_id = evening.server(boards=True)
    evening.status = ServerStatus.STOPPED
    evening.round(server_id, "Ana", "Bob")  # the server stops right after the round
    assert evening.post(server_id, "/evenings").status_code == 200
    assert evening.sent == []

    evening.status = ServerStatus.RUNNING
    evening.service.on_ready(server_id)
    assert evening.shown()["general"] == [(1, "Ana", "3 points")]


def test_only_a_lobby_with_boards_is_told_the_ranking(evening: Evening) -> None:
    older = evening.server()
    evening.round(older, "Ana", "Bob")
    evening.service.on_ready(older)
    evening.service.on_ready(evening.server(minigames=False, boards=True, port=25566))
    evening.service.on_ready("f" * 32)  # deleted meanwhile
    assert evening.sent == []


def test_every_start_of_a_server_is_told_to_the_lobby(client: TestClient) -> None:
    state: Any = client.app.state  # type: ignore[attr-defined]
    assert state.minigames_evening.on_ready in state.processes.ready_listeners


def test_live_state(evening: Evening) -> None:
    server_id = evening.server()
    Console(server_id, evening.tracker).play("Ana", "Bob")
    body = evening.get(server_id)
    assert body["update_available"] is False
    game = next(game for game in body["games"] if game["id"] == "spleef")
    assert (game["name"], game["phase"], game["players"]) == ("Spleef", "playing", ["Ana", "Bob"])
    assert body["online"] == ["Ana", "Bob"]


def test_a_disconnected_player_is_no_longer_in_a_game(evening: Evening) -> None:
    server_id = evening.server()
    Console(server_id, evening.tracker).place(2, "Ana", "Bob")
    evening.online = ["Ana"]
    game = next(g for g in evening.get(server_id)["games"] if g["id"] == "spleef")
    assert game["players"] == ["Ana"]


def test_a_deleted_server_does_not_break_the_console(evening: Evening) -> None:
    evening.round("f" * 32, "Ana", "Bob")  # nothing raised in the console's thread


# --------------------------------------------------------------------------- titles (ADR 0072)


def _titles(evening: Evening, server_id: str, **body: Any) -> httpx2.Response:
    return evening.client.put(_url(server_id, "/titles"), json=body)


def test_the_titles_are_kept_and_told_to_the_game(evening: Evening) -> None:
    server_id = evening.server(titles=True)
    body = evening.get(server_id)
    assert (body["founder"], body["admins"], body["titles_ready"]) == (None, [], True)

    response = _titles(evening, server_id, founder="ana", admins=["Cyd"])
    assert response.status_code == 200, response.text
    assert (response.json()["founder"], response.json()["admins"]) == ("Ana", ["Cyd"]), (
        "the game tells « ana » from « Ana »"
    )
    told = (
        'function minijeux:titres/maj {"joueurs": '
        '[{"nom": "Ana", "rang": 1}, {"nom": "Cyd", "rang": 2}]}'
    )
    assert evening.sent == [told]

    evening.sent.clear()
    evening.service.on_ready(server_id)
    assert evening.sent == [told]

    assert _titles(evening, server_id, founder=None, admins=[]).status_code == 200
    assert evening.sent[-1] == 'function minijeux:titres/maj {"joueurs": []}'


def test_titles_wait_for_a_stopped_or_older_server(evening: Evening) -> None:
    older = evening.server()
    assert evening.get(older)["titles_ready"] is False
    assert _titles(evening, older, founder="Ana", admins=[]).status_code == 200
    evening.status = ServerStatus.STOPPED
    stopped = evening.server(titles=True, port=25566)
    assert _titles(evening, stopped, founder="Ana", admins=[]).status_code == 200
    assert evening.sent == []
    assert evening.get(stopped)["founder"] == "Ana"


@pytest.mark.parametrize(
    "body",
    [
        {"founder": "@a", "admins": []},
        {"founder": 'A"}', "admins": []},
        {"founder": None, "admins": ["Ana Bob"]},
        {"founder": "Ana", "admins": [f"Admin_{n}" for n in range(11)]},
        {"founder": "Ana"},
        {"founder": "Ana", "admins": [], "autre": 1},
    ],
)
def test_only_names_of_players_get_a_title(evening: Evening, body: dict[str, Any]) -> None:
    server_id = evening.server(titles=True)
    assert _titles(evening, server_id, **body).status_code == 422
    assert evening.sent == []


def test_nobody_has_two_titles(evening: Evening) -> None:
    server_id = evening.server(titles=True)
    body = _titles(evening, server_id, founder="Ana", admins=["ana", "Bob", "bob"]).json()
    assert (body["founder"], body["admins"]) == ("Ana", ["Bob"])


def test_titles_are_for_minigames_servers(evening: Evening) -> None:
    server_id = evening.server(minigames=False)
    assert _refusal(_titles(evening, server_id, founder="Ana", admins=[])) == (404, "not_minigames")


def test_the_players_to_choose_from(evening: Evening) -> None:
    server_id = evening.server()
    (evening.servers_dir / server_id / "ops.json").write_text(
        json.dumps([{"uuid": "x", "name": "Zoe", "level": 4}]), encoding="utf-8"
    )
    evening.round(server_id, "Cyd", "Bob")
    assert evening.get(server_id)["known_players"] == ["Ana", "Bob", "Cyd", "Zoe"]


def test_the_profiles_get_the_rounds_played_before_them(evening: Evening) -> None:
    """The game counts by itself since then; the older rounds are only known here."""
    server_id = evening.server(profiles=True)
    evening.round(server_id, "Ana", "Bob")
    evening.round(server_id, "Ana", "Cyd", game="tnt_run")
    evening.service.new_evening(server_id)  # those of every evening count
    evening.sent.clear()
    evening.service.on_ready(server_id)
    told = {}
    for command in evening.sent:
        order, values = command.split(" {", 1)
        assert order == "function minijeux:profil/importe"
        assert len(command.encode()) < 1400, "a longer command breaks the connection"
        given = json.loads("{" + values)
        told[given.pop("nom")] = given
        assert set(given) == {f"{game}_{key}" for game in GAMES for key in "pv"}
    assert set(told) == {"Ana", "Bob", "Cyd"}
    assert {key: n for key, n in told["Ana"].items() if n} == {
        **{"spleef_p": 1, "spleef_v": 1},
        **{"tnt_run_p": 1, "tnt_run_v": 1},
    }
    assert {key: n for key, n in told["Bob"].items() if n} == {"spleef_p": 1}


def test_an_older_lobby_gets_no_profile(evening: Evening) -> None:
    server_id = evening.server()
    evening.round(server_id, "Ana", "Bob")
    evening.sent.clear()
    evening.service.on_ready(server_id)
    assert evening.sent == []
