"""The boat race: three laps on ice, on six tracks (ADR 0080, ADR 0096)."""

import json
import re
from collections import deque
from functools import cache
from itertools import pairwise

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack, drawing

TRACKS = ["bateaux", *(f"bateaux_m{k}" for k in range(2, 7))]
ICE = ("packed_ice", "blue_ice", "ice")
LAPS = 3
every = pytest.mark.parametrize("track", TRACKS)


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _gates(track: str, name: str = "passe") -> list[tuple[float, ...]]:
    """The boxes to cross, in order: x, y, z, dx, dy, dz."""
    found = re.findall(
        r"if score #g mj_n matches (\d+) if entity @s\[x=(\S+?),y=(\S+?),z=(\S+?),"
        rf"dx=(\S+?),dy=(\S+?),dz=(\S+?)\] run return run function minijeux:{track}/{name}",
        _function(f"{track}/joueur"),
    )
    assert [int(k) for k, *_ in found] == list(range(len(found)))
    return [tuple(map(float, box)) for _, *box in found]


@cache
def _blocks(track: str) -> dict[tuple[int, int, int], str]:
    """What stands around the level of the ice: five blocks below a boat, three above."""
    y = int(_gates(track)[0][1])
    out: dict[tuple[int, int, int], str] = {}
    for (x1, y1, z1, x2, y2, z2), block in drawing(track):
        for b in range(max(y1, y - 5), min(y2, y + 3) + 1):
            for x in range(x1, x2 + 1):
                for z in range(z1, z2 + 1):
                    if block == "air":
                        out.pop((x, b, z), None)
                    else:
                        out[x, b, z] = block
    return out


def _back(track: str) -> list[tuple[float, ...]]:
    """Where a boat comes back after each gate: x, y, z, yaw."""
    found = re.findall(
        r"^execute if score #g mj_n matches (\d+) run tp @s (\S+) (\S+) (\S+) (\S+) 0$",
        _function(f"{track}/retour"),
        re.M,
    )
    assert [int(k) for k, *_ in found] == list(range(len(found)))
    return [tuple(map(float, spot)) for _, *spot in found]


def test_the_race_is_a_game_one_can_try_alone() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "bateaux")
    assert (game.name, game.min_players) == ("Course de bateaux", 1)


def test_there_are_six_tracks_and_no_two_alike() -> None:
    races = [race for race in minigames_bundle().races if race.game == "bateaux"]
    assert [race.id for race in races] == TRACKS
    assert len({race.map for race in races}) == 6
    assert len({tuple(_gates(track)) for track in TRACKS}) == 6


@every
def test_the_ice_leads_from_each_gate_to_the_next(track: str) -> None:
    """A boat cannot climb: one level from end to end, two blocks of air, and nothing to hit."""
    blocks, gates = _blocks(track), _gates(track)
    y = int(gates[0][1])  # what one drives on is just below
    free = {
        (a, c)
        for (a, b, c), block in blocks.items()
        if b == y - 1
        and block in ICE
        and all((a, y + k, c) not in blocks or "light[" in blocks[a, y + k, c] for k in range(3))
    }
    start = _back(track)[0]
    seen = {(int(start[0] // 1), int(start[2] // 1))}
    assert seen <= free
    queue = deque(seen)
    while queue:
        a, c = queue.popleft()
        for spot in ((a + 1, c), (a - 1, c), (a, c + 1), (a, c - 1)):
            if spot in free and spot not in seen:
                seen.add(spot)
                queue.append(spot)
    for x, _, z, dx, _, dz in gates:
        inside = [
            (a, c) for a, c in seen if x <= a + 0.5 <= x + dx + 1 and z <= c + 0.5 <= z + dz + 1
        ]
        assert len(inside) >= 40, (x, z)


def test_ice_never_melts() -> None:
    """The clear one does so near a lamp, on a random tick: there are none."""
    start = _function("construire")
    for world in ("minecraft:overworld", "minijeux:arenes"):
        assert f"execute in {world} run gamerule random_tick_speed 0\n" in start


@every
def test_nobody_leaves_the_ice_but_by_falling(track: str) -> None:
    """Beside the ice: a curb, or a fall into water, lava or nothing, back to the last gate."""
    blocks = _blocks(track)
    y = int(_gates(track)[0][1])
    ice = {(a, c) for (a, b, c), block in blocks.items() if b == y - 1 and block in ICE}
    falls = 0
    for a, c in ice:
        for spot in ((a + 1, c), (a - 1, c), (a, c + 1), (a, c - 1)):
            if spot in ice or (spot[0], y, spot[1]) in blocks:
                continue
            column = [blocks.get((spot[0], y - k, spot[1]), "") for k in range(1, 4)]
            first = next(filter(None, column), "")
            assert first == "" or first.startswith(("water", "lava")), (spot, column)
            falls += 1
    assert falls > 40 or track == "bateaux_m2"  # its lake is frozen: one never falls there


@every
def test_a_gate_is_wider_than_the_ice_and_longer_than_a_tick(track: str) -> None:
    for _, _, _, dx, dy, dz in _gates(track):
        assert min(dx, dz) + 1 >= 5  # a boat on blue ice does 3.6 blocks in one tick
        assert max(dx, dz) + 1 >= 12
        assert dy >= 1


@every
def test_who_misses_a_gate_comes_back_to_the_last_one_in_the_right_direction(track: str) -> None:
    gates, back = _gates(track), _back(track)
    assert len(back) == len(gates)
    for k, (x, y, z, yaw) in enumerate(back):
        ax, _, az, dx, _, dz = gates[k - 1]  # the box crossed to be at stage k
        assert ax <= x <= ax + dx + 1 and az <= z <= az + dz + 1, k
        assert y == gates[0][1]
        assert -180 <= yaw <= 180


@every
def test_three_laps_and_no_less(track: str) -> None:
    gates = len(_gates(track))
    crossed = _function(f"{track}/passe")
    lines = crossed.splitlines()
    assert lines[0] == "scoreboard players add @s mj_etape 1"
    end = f"execute if score @s mj_etape matches {LAPS * gates}.. run return run"
    assert f"{end} function minijeux:{track}/arrivee" in lines
    for lap in range(1, LAPS):
        assert f"if score @s mj_etape matches {lap * gates} run " in crossed
    load = _function("charge")
    assert f"scoreboard players set #portes_{track} mj_n {gates}\n" in load
    assert f"%= #portes_{track} mj_n" in _function(f"{track}/joueur")


@every
def test_the_place_is_told_at_each_gate(track: str) -> None:
    """The first there reads 1: a count for each stage of the race, set back when it starts."""
    counted = f"mj_passe_{track}"
    assert f"scoreboard objectives add {counted} dummy\n" in _function("charge")
    assert f"scoreboard players reset * {counted}\n" in _function(f"{track}/depart")
    assert _function(f"{track}/rang").splitlines() == [
        f"$scoreboard players add #$(etape) {counted} 1",
        f"$scoreboard players operation @s mj_ba_rang = #$(etape) {counted}",
    ]


def test_everyone_keeps_their_own_boat() -> None:
    """Out of it, or in the one of somebody else: back to the last gate, in a new one."""
    ride = _function("bateau/embarque")
    assert "Invulnerable:1b" in ride
    assert re.search(r"ride @s mount @e\[tag=mj_ba_neuf", ride)
    assert "scoreboard players operation @e[tag=mj_ba_neuf,limit=1] mj_ba = @s mj_ba" in ride
    for track in TRACKS:
        player = _function(f"{track}/joueur").splitlines()
        look = "on vehicle if score @s mj_ba = #b mj_n"
        out = "if score #ok mj_n matches 0 run return run"
        at = [next(k for k, line in enumerate(player) if part in line) for part in (look, out)]
        assert at == sorted(at)
        back = _function(f"{track}/retour")
        assert "mj_pr_faute" in back
        assert "execute at @s run function minijeux:bateau/embarque\n" in back


@every
def test_getting_out_before_the_start_costs_nothing(track: str) -> None:
    first = _function(f"{track}/retour").splitlines()[0]
    assert first.startswith(f"execute if score #{track}_t mj_n matches ..59 ")
    assert first.endswith("run return run function minijeux:bateau/embarque")


def test_no_boat_is_left_behind() -> None:
    empty = _function("bateau/vides").splitlines()
    assert empty[-1].endswith("run kill @e[type=#minecraft:boat,tag=mj_ba_vide,distance=0..]")
    for track in TRACKS:
        assert "function minijeux:bateau/vides" in _function(f"{track}/course")
        for name in ("pret", "termine"):
            assert "kill @e[type=#minecraft:boat,tag=mj_ba,x=" in _function(f"{track}/{name}")


def test_races_on_two_tracks_never_mix() -> None:
    """One that ends or starts takes neither the boats nor the places of the other."""
    pack = _data_pack()
    areas = []
    for track in TRACKS:
        own = "".join(t for path, t in pack.items() if path.startswith(f"function/{track}/"))
        for other in TRACKS:
            marks = rf"#{other}_(?!m\d)|mj_(vivant|passe|record)_{other}\b|minijeux:{other}/"
            assert bool(re.search(marks, own)) == (other == track), (track, other)
        (box,) = set(re.findall(r"tag=mj_ba,x=(-?\d+),y=0,z=-?\d+,dx=(\d+),", own))
        areas.append((int(box[0]), int(box[0]) + int(box[1])))
    areas.sort()
    assert all(a[1] < b[0] for a, b in pairwise(areas))
    # the empty ones are looked for everywhere, so whoever races anywhere keeps theirs
    kept = "execute as @a[tag=!mj_arrive] on vehicle run tag @s remove mj_ba_vide"
    assert kept in _function("bateau/vides").splitlines()


@every
def test_the_grid_is_closed_until_the_start(track: str) -> None:
    """In front and behind: nobody goes round the other way during the countdown."""
    walls = re.findall(r"run fill (.*) pink_stained_glass", _function(f"{track}/depart"))
    opened = re.findall(
        r"matches 60 run execute in \S+ run fill (.*) air", _function(f"{track}/course")
    )
    assert len(walls) == 2 and walls == opened
    # these orders do nothing where the world is not loaded: the start is, before a race
    (row,) = re.findall(rf" a\.{track} set value (.+)$", _function("veille/remise"), re.M)
    strips = [tuple(map(int, strip.values())) for strip in json.loads(row)["r"]]
    boxes = [(x1, z1, x2 + 15, z2 + 15) for x1, z1, x2, z2 in strips]
    sign = re.search(
        rf"summon text_display (\S+) \S+ (\S+) \{{Tags:\[[^\]]*mj_record_{track}[,\]]",
        "".join(_data_pack().values()),
    )
    assert sign
    spots = [(float(sign[1]), float(sign[2]))]
    for wall in walls:
        x, _, z, x2, _, z2 = map(int, wall.split())
        spots += [(x, z), (x2, z2)]
    assert all(
        any(b[0] <= x <= b[2] + 1 and b[1] <= z <= b[3] + 1 for b in boxes) for x, z in spots
    )


@every
def test_who_has_finished_watches_the_others(track: str) -> None:
    assert f"function minijeux:{track}/regarde" in _function(f"{track}/arrivee")
    assert "gamemode spectator @s" in _function(f"{track}/regarde")


@every
def test_the_last_ones_are_brought_out_of_their_boat(track: str) -> None:
    assert "tp @s " in _function(f"{track}/perdu")


@every
def test_a_gate_jumped_over_by_a_slow_connection_still_counts(track: str) -> None:
    """Boats do two blocks a tick: after a hiccup, one gate may never have been touched."""
    gates, ahead = _gates(track), _gates(track, "saute")
    assert ahead == [*gates[1:], gates[0]]
    assert _function(f"{track}/saute").splitlines() == [
        f"function minijeux:{track}/passe",
        f"execute if entity @s[tag=!mj_arrive] run function minijeux:{track}/passe",
    ]
