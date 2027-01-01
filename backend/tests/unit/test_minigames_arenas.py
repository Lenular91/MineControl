"""Which arena a number of the console means, on every kind of server (ADR 0099, 0101)."""

import json
from pathlib import Path

import pytest

from minecontrol.services.minigames import DATAPACK, installed_arenas
from minecontrol.services.minigames_tracker import Arenas, MinigamesTracker, RoundResult
from support.minigames_evening import SID, Console, _arena, _results

Rooms = list[tuple[str, str]]


def _rooms(count: int) -> Rooms:
    """Each has a game of its own: a round counted for another one is seen at once."""
    return [(f"jeu{k}", f"jeu{k}") for k in range(1, count + 1)]


def _server(directory: Path, rooms: Rooms, *, told: str, balcony: int = 1000) -> None:
    """told: « file » by minecontrol.json; « arenas » by the settings of each arena alone."""
    for number, (arena, _) in enumerate(rooms, 1):
        _arena(directory, arena, number, balcony=balcony)
    _tell(directory, rooms if told == "file" else None)


def _tell(directory: Path, rooms: Rooms | None) -> None:
    text = "{" if rooms is None else json.dumps({"revision": 50, "arenas": rooms})
    (directory / DATAPACK / "minecontrol.json").write_text(text)


def _play(directory: Path, rooms: Rooms, number: int, balcony: int) -> list[object]:
    """A round in that arena, watched by Eve. Answers who watched which game, and the rounds."""
    games = [game for _, game in rooms]
    tracker = MinigamesTracker(games, installed=lambda _sid: installed_arenas(directory))
    seen: list[tuple[str, list[RoundResult]]] = []
    tracker.on_round = lambda _sid, game, results: seen.append((game, results))
    console = Console(tracker=tracker)
    console.place(number, "Ana", "Bob")
    console.place(balcony + number, "Eve")
    arena = f"jeu{number}"
    console.phase(arena, 1)
    console.phase(arena, 2)
    watched = [game for game, state in tracker.state(SID).items() if state.watching]
    console.rank("Bob", 2)
    console.phase(arena, 3)
    console.rank("Ana", 1)
    console.place(0, "Ana", "Bob", "Eve")
    tracker.end(SID)
    return [watched, seen]


WON = _results(("Ana", 1, 3), ("Bob", 2, 0))


@pytest.mark.parametrize("told", ["file", "arenas"])
@pytest.mark.parametrize("count", [99, 100, 101, 400, 999])
def test_the_points_go_to_the_game_that_was_played(tmp_path: Path, count: int, told: str) -> None:
    rooms = _rooms(count)
    _server(tmp_path, rooms, told=told)
    assert installed_arenas(tmp_path) == Arenas(tuple(rooms), 1000)
    for number in {1, 9, 10, 99, count - 1, count}:
        game = f"jeu{number}"
        assert _play(tmp_path, rooms, number, 1000) == [[game], [(game, WON)]]


def test_an_older_server_has_its_balconies_after_100(tmp_path: Path) -> None:
    rooms = _rooms(99)
    _server(tmp_path, rooms, told="arenas", balcony=100)
    assert installed_arenas(tmp_path) == Arenas(tuple(rooms), 100)
    for number in (1, 2, 99):
        game = f"jeu{number}"
        assert _play(tmp_path, rooms, number, 100) == [[game], [(game, WON)]]


@pytest.mark.parametrize(("revision", "balcony"), [(48, 100), (49, 100), (50, 1000), (51, 1000)])
def test_the_file_of_a_server_tells_its_numbering(
    tmp_path: Path, revision: int, balcony: int
) -> None:
    rooms = _rooms(3)
    _server(tmp_path, rooms, told="file", balcony=balcony)
    text = json.dumps({"revision": revision, "arenas": rooms})
    (tmp_path / DATAPACK / "minecontrol.json").write_text(text)
    assert installed_arenas(tmp_path) == Arenas(tuple(rooms), balcony)


@pytest.mark.parametrize("told", ["file", "arenas"])
@pytest.mark.parametrize("lost", [1, 50, 101])
def test_a_list_with_a_missing_arena_gives_no_points(tmp_path: Path, lost: int, told: str) -> None:
    """Without the last one, 101 was taken for the balcony of the first game."""
    rooms = _rooms(101)
    _server(tmp_path, rooms, told=told)
    left = [room for number, room in enumerate(rooms, 1) if number != lost]
    if told == "file":
        _tell(tmp_path, left)
        (tmp_path / f"plugins/ArenaSpleef/arenas/jeu{lost}.yml").unlink()
    else:
        (tmp_path / f"plugins/ArenaSpleef/arenas/jeu{lost}.yml").unlink()
    assert installed_arenas(tmp_path) is None
    for number in (1, 101):
        assert _play(tmp_path, rooms, number, 1000) == [[], []]


@pytest.mark.parametrize("count", [2, 59, 99, 100, 101, 400, 999])
def test_a_shuffled_list_never_wins_over_the_arenas(tmp_path: Path, count: int) -> None:
    """The console prints the numbers of the arenas' own settings, whatever the list says."""
    rooms = _rooms(count)
    _server(tmp_path, rooms, told="file")
    swapped = [rooms[-1], *rooms[1:-1], rooms[0]]
    _tell(tmp_path, swapped)
    assert installed_arenas(tmp_path) == Arenas(tuple(rooms), 1000)
    for number in (1, count):
        game = f"jeu{number}"
        assert _play(tmp_path, rooms, number, 1000) == [[game], [(game, WON)]]
    # The arenas exist, each under the name of another game
    _tell(tmp_path, [(arena, swapped[k][1]) for k, (arena, _) in enumerate(rooms)])
    assert installed_arenas(tmp_path) == Arenas(tuple(rooms), 1000)


@pytest.mark.parametrize("told", ["file", "arenas"])
def test_two_arenas_with_the_same_number_give_no_points(tmp_path: Path, told: str) -> None:
    rooms = _rooms(101)
    _server(tmp_path, rooms, told=told)
    _arena(tmp_path, "jeu101", 1)
    assert installed_arenas(tmp_path) is None


@pytest.mark.parametrize("change", ["short", "twice", "swapped name"])
def test_a_wrong_file_is_replaced_by_what_the_arenas_say(tmp_path: Path, change: str) -> None:
    rooms = _rooms(101)
    _server(tmp_path, rooms, told="file")
    wrong = {
        "short": rooms[:-1],
        "twice": [*rooms, rooms[0]],
        "swapped name": [*rooms[:-1], ("autre", "autre")],
    }[change]
    _tell(tmp_path, wrong)
    assert installed_arenas(tmp_path) == Arenas(tuple(rooms), 1000)


@pytest.mark.parametrize(
    "orders",
    [
        "",  # no number at all
        "mj_lieu 3;",  # who watches is not told
        "mj_lieu 3; mj_lieu 1002;",  # its balcony is that of another arena
        "mj_lieu 3; mj_lieu 103;",  # not the numbering of the others
        "mj_lieu 1000; mj_lieu 2000;",  # too far
        "mj_lieu 3; mj_lieu 1003; mj_lieu 7;",
    ],
)
def test_an_arena_that_is_not_as_expected_gives_no_points(tmp_path: Path, orders: str) -> None:
    rooms = _rooms(3)
    _server(tmp_path, rooms, told="arenas")
    text = orders.replace("mj_lieu", "scoreboard players set %player% mj_lieu")
    (tmp_path / "plugins/ArenaSpleef/arenas/jeu3.yml").write_text(text)
    assert installed_arenas(tmp_path) is None


@pytest.mark.parametrize("number", [60, 99, 100, 101, 159, 1000, 1060, 1999])
def test_a_number_that_no_arena_has_counts_for_nobody(number: int) -> None:
    """Whatever the reason, points are lost rather than given to the wrong game."""
    rooms = tuple(_rooms(59))
    tracker = MinigamesTracker([game for _, game in rooms], installed=lambda _sid: Arenas(rooms))
    rounds: list[object] = []
    tracker.on_round = lambda *done: rounds.append(done)
    console = Console(tracker=tracker)
    console.place(number, "Ana", "Bob")
    console.rank("Bob", 2)
    console.rank("Ana", 1)
    assert not [s for s in tracker.state(SID).values() if s.players or s.watching]
    console.place(0, "Ana", "Bob")
    tracker.end(SID)
    assert rounds == []
