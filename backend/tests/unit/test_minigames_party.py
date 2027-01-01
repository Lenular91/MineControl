"""Block Party: the music stops, one colour stays, the rest of the floor goes (ADR 0086)."""

import json
import re
from collections import deque
from itertools import pairwise

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack, _settings, drawing, structure

I = "#block_party_"  # noqa: E741
COLOURS = (
    "white",
    "black",
    "red",
    "orange",
    "yellow",
    "lime",
    "blue",
    "light_blue",
    "pink",
    "purple",
)
SIDE = 36
STEP = 0.28  # blocks by tick, for who runs
REACT = 9  # ticks before one starts to run


def _function(name: str) -> str:
    return _data_pack()[f"function/block_party/{name}.mcfunction"]


def _patterns() -> list[tuple[str, tuple[int, int, int]]]:
    """The floors, in the order of their numbers: structure and corner."""
    found = re.findall(
        r"if score #block_party_motif mj_n matches (\d+) run "
        r"place template minijeux:(\S+) (-?\d+) (-?\d+) (-?\d+)",
        _function("sol"),
    )
    assert [int(k) for k, *_ in found] == list(range(1, len(found) + 1))
    return [(name, (int(x), int(y), int(z))) for _, name, x, y, z in found]


def _floor(name: str) -> dict[tuple[int, int], str]:
    held = structure(name)
    names = [
        e["Name"].removeprefix("minecraft:").removesuffix("_concrete") for e in held["palette"]
    ]
    return {(b["pos"][0], b["pos"][2]): names[b["state"]] for b in held["blocks"]}


def _farthest(floor: dict[tuple[int, int], str]) -> int:
    """The longest way to a colour, from the worst place."""
    worst = 0
    for colour in COLOURS:
        away = {spot: 0 for spot, kind in floor.items() if kind == colour}
        queue = deque(away)
        while queue:
            x, z = queue.popleft()
            for spot in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if spot in floor and spot not in away:
                    away[spot] = away[x, z] + 1
                    queue.append(spot)
        worst = max(worst, *away.values())
    return worst


def test_the_game_is_there_and_can_be_tried_alone() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "block_party")
    assert (game.name, game.min_players) == ("Block Party", 2)  # alone, a training


def test_each_floor_shows_the_ten_colours() -> None:
    patterns = _patterns()
    assert len(patterns) >= 24
    assert len({corner for _, corner in patterns}) == 1
    for name, _ in patterns:
        floor = _floor(name)
        assert set(floor) == {(x, z) for x in range(SIDE) for z in range(SIDE)}, name
        for colour in COLOURS:
            assert sum(kind == colour for kind in floor.values()) >= 12, (name, colour)
        assert set(floor.values()) == set(COLOURS), name


def test_there_is_always_time_to_reach_the_colour() -> None:
    """Rounds get shorter, and only the floors where every colour is near stay in the draw."""
    far = [_farthest(_floor(name)) for name, _ in _patterns()]
    text = _function("choisit")
    times = [
        (int(low), int(high or 999), int(ticks))
        for low, high, ticks in re.findall(
            r"if score #block_party_manche mj_n matches (\d+)\.\.(\d*) run "
            r"scoreboard players set #block_party_c mj_n (\d+)",
            text,
        )
    ]
    draws = [
        (int(low), int(high or 999), int(last))
        for low, high, last in re.findall(
            r"if score #block_party_manche mj_n matches (\d+)\.\.(\d*) store result score "
            r"#block_party_motif mj_n run random value 1\.\.(\d+)",
            _function("sol"),
        )
    ]
    assert times[0][0] == draws[0][0] == 1
    assert times[-1][1] == draws[-1][1] == 999
    for table in (times, draws):
        assert all(b[0] == a[1] + 1 for a, b in pairwise(table))  # each round has its line
    assert [t for *_, t in times] == sorted((t for *_, t in times), reverse=True)
    assert times[0][2] >= 90 and times[-1][2] <= 40
    for low, high, ticks in times:
        for a, b, last in draws:
            if a <= high and low <= b:  # as the crow flies is shorter: one runs across
                assert max(far[:last]) * 0.8 <= (ticks - REACT) * STEP, (low, last)


def test_only_the_colour_called_stays() -> None:
    pack = _data_pack()
    fall = _function("chute")
    for number, colour in enumerate(COLOURS, 1):
        kept = re.search(
            rf"if score {I}ruse mj_n matches \d+\.\.\d+ if score {I}coul mj_n matches {number} run "
            r"fill (.+) air replace #minijeux:(\S+)",
            fall.replace(
                f"unless score {I}ruse mj_n matches 2", f"if score {I}ruse mj_n matches 0..9"
            ),
        )
        assert kept, colour
        gone = json.loads(pack[f"tags/block/{kept[2]}.json"])["values"]
        assert set(gone) == {f"minecraft:{c}_concrete" for c in COLOURS if c != colour}
        turned = f"if score {I}ruse mj_n matches 2 if score {I}coul mj_n matches {number} run fill "
        (line,) = (line for line in fall.splitlines() if turned in line)
        assert line.endswith(f" air replace minecraft:{colour}_concrete")  # « à l'envers »
        x1, y1, z1, x2, y2, z2 = map(int, kept[1].split())
        _, corner = _patterns()[0]
        assert ((x1, y1, z1), (x2 - x1, y2 - y1, z2 - z1)) == (corner, (SIDE - 1, 0, SIDE - 1))


def test_those_who_fall_together_share_a_place() -> None:
    judge = _function("juge")
    lines = judge.splitlines()
    left = next(k for k, line in enumerate(lines) if "store result score #n mj_n" in line)
    assert "@a[tag=mj_bp_joue]" in lines[left]
    out = _function("classe")
    assert "scoreboard players operation @a[tag=mj_bp_tombe] mj_place = #n mj_n" in out
    assert "scoreboard players add @a[tag=mj_bp_tombe] mj_place 1" in out
    assert "tag @a[tag=mj_bp_tombe] add mj_bp_classe" in out
    # nobody left: the round is played again, but not for ever (two sleepers would never end)
    again = [line for line in lines if "block_party/rejoue" in line]
    assert len(again) == 1 and f"score {I}rejoue mj_n matches ..1" in again[0]
    assert any("block_party/ensemble" in line for line in lines[lines.index(again[0]) :])
    assert "tag @a[tag=mj_bp_tombe] add mj_bp_joue" in _function("rejoue")
    assert "scoreboard players set @a[tag=mj_bp_tombe] mj_place 1" in _function("ensemble")


def test_the_last_one_on_the_floor_wins_and_a_training_gives_no_place() -> None:
    judge = _function("juge")
    (won,) = (line for line in judge.splitlines() if "block_party/gagne" in line)
    assert f"if score {I}seul mj_n matches 0" in won and "if score #n mj_n matches 1 " in won
    assert "tag @a[tag=mj_bp_joue] add mj_bp_classe" in _function("gagne")
    assert "mj_bp_classe" not in _function("bilan")
    assert (
        "mj_me_block_party > @s mj_bp_manche"
        in _data_pack()["function/profil/compte_block_party.mcfunction"]
    )


def test_nobody_leaves_the_floor_but_by_falling() -> None:
    blocks: dict[tuple[int, int, int], str] = {}
    for (x1, y1, z1, x2, y2, z2), block in drawing("block_party"):
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    blocks[x, y, z] = block
    _, (x0, floor, z0) = _patterns()[0]
    low = int(re.search(r"\[y=-64,dy=(\d+)\]", _function("partie"))[1]) - 64  # type: ignore[index]
    assert low < floor - 3
    for a in range(-1, SIDE + 1):
        for b in range(-1, SIDE + 1):
            x, z = x0 + a, z0 + b
            if a in (-1, SIDE) or b in (-1, SIDE):
                if {a, b} <= {-1, SIDE}:
                    continue
                for y in range(floor, floor + 6):  # a wall that nobody sees, nor climbs
                    assert blocks.get((x, y, z)) == "barrier", (x, y, z)
            else:
                assert not [
                    y for y in range(low, floor + 8) if y != floor and (x, y, z) in blocks
                ], (x, z)


def test_the_places_of_the_players() -> None:
    """Twenty on the floor at the start, and as many around it for who is out."""
    seats = re.findall(r"run tp @s (\S+) (\S+) (\S+) facing", _function("place"))
    assert len(seats) == len(set(seats)) == 20
    starts = re.findall(r"run tp @s (\S+) (\S+) (\S+) facing", _function("entre"))
    assert len(starts) == len(set(starts)) == 20
    _, (x0, floor, z0) = _patterns()[0]
    for x, y, z in starts:
        assert x0 <= float(x) < x0 + SIDE and z0 <= float(z) < z0 + SIDE
        assert float(y) == floor + 1


def test_the_music_stops_with_the_dance_and_runs_faster() -> None:
    turn = _function("partie")
    (played,) = (line for line in turn.splitlines() if "block_party/musique" in line)
    assert f"if score {I}e mj_n matches 1 " in played
    pack = _data_pack()
    steps = [name for name in pack if name.startswith("function/block_party/note/")]
    assert len(steps) == 64
    assert (
        sum("playsound minecraft:block.note_block." in pack[name] for name in steps) > 48
    )  # few rests
    speeds = re.findall(
        rf"set {I}bat mj_n (\d)", _function("musique") + _function("danse") + _function("tirage")
    )
    assert {"3", "2"} <= set(speeds)


def test_the_plugin_lets_nobody_break_the_floor() -> None:
    arena = _settings("ArenaSpleef/arenas/block_party.yml")
    assert "block-break{enabled=false}" in arena["options"]
    assert arena["team-options"]["team-amount"] == "1+"
