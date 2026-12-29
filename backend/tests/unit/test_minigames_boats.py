"""The boat race: three laps on ice around a Japanese garden (ADR 0080)."""

import re
from collections import deque

from test_minigames_create import _data_pack, drawing

from minecontrol.services.minigames import minigames_bundle

NAME = "minijeux:bateaux"
ICE = ("packed_ice", "blue_ice")
LAPS = 3


def _function(name: str) -> str:
    return _data_pack()[f"function/bateaux/{name}.mcfunction"]


def _gates() -> list[tuple[float, ...]]:
    """The boxes to cross, in order: x, y, z, dx, dy, dz."""
    found = re.findall(
        r"if score #g mj_n matches (\d+) if entity @s\[x=(\S+?),y=(\S+?),z=(\S+?),"
        r"dx=(\S+?),dy=(\S+?),dz=(\S+?)\] run return run function minijeux:bateaux/passe",
        _function("joueur"),
    )
    assert [int(k) for k, *_ in found] == list(range(len(found)))
    return [tuple(map(float, box)) for _, *box in found]


def _blocks() -> dict[tuple[int, int, int], str]:
    out: dict[tuple[int, int, int], str] = {}
    for (x1, y1, z1, x2, y2, z2), block in drawing("bateaux"):
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    if block == "air":
                        out.pop((x, y, z), None)
                    else:
                        out[x, y, z] = block
    return out


def _back(k: int) -> tuple[float, ...]:
    """Where a boat comes back after gate k: x, y, z, yaw."""
    found = re.search(r"^tp @s (\S+) (\S+) (\S+) (\S+) 0$", _function(f"retour_{k}"), re.M)
    assert found
    return tuple(map(float, found.groups()))


def test_the_race_is_a_game_one_can_try_alone() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "bateaux")
    assert (game.name, game.min_players) == ("Course de bateaux", 1)


def test_the_ice_leads_from_each_gate_to_the_next() -> None:
    """A boat cannot climb: one level from end to end, two blocks of air, and nothing to hit."""
    blocks, gates = _blocks(), _gates()
    y = int(gates[0][1])  # what one drives on is just below
    free = {
        (a, c)
        for (a, b, c), block in blocks.items()
        if b == y - 1
        and block in ICE
        and all((a, y + k, c) not in blocks or "light[" in blocks[a, y + k, c] for k in range(3))
    }
    start = _back(0)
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
    assert not [block for block in blocks.values() if block == "ice"]  # it melts near a lamp


def test_nobody_leaves_the_ice_but_into_the_water() -> None:
    """Beside the ice: a curb, or the lake, which sends back to the last gate."""
    blocks = _blocks()
    y = int(_gates()[0][1])
    ice = {(a, c) for (a, b, c), block in blocks.items() if b == y - 1 and block in ICE}
    water = 0
    for a, c in ice:
        for spot in ((a + 1, c), (a - 1, c), (a, c + 1), (a, c - 1)):
            if spot in ice or (spot[0], y, spot[1]) in blocks:
                continue
            column = [blocks.get((spot[0], y - k, spot[1]), "") for k in range(1, 6)]
            assert any(block.startswith("water") for block in column), spot
            water += 1
    assert water > 40


def test_a_gate_is_wider_than_the_ice_and_longer_than_a_tick() -> None:
    for _, _, _, dx, dy, dz in _gates():
        assert min(dx, dz) + 1 >= 5  # a boat on blue ice does 3.6 blocks in one tick
        assert max(dx, dz) + 1 >= 12
        assert dy >= 1


def test_who_misses_a_gate_comes_back_to_the_last_one_in_the_right_direction() -> None:
    gates = _gates()
    last = len(gates)
    for k in range(last):
        x, y, z, yaw = _back(k)
        ax, _, az, dx, _, dz = gates[(k - 1) % last]  # the box crossed to be at stage k
        assert ax <= x <= ax + dx + 1 and az <= z <= az + dz + 1, k
        assert y == gates[0][1]
        assert -180 <= yaw <= 180
        order = f"if score #g mj_n matches {k} run return run function {NAME}/retour_{k}"
        assert order in _function("retour")


def test_three_laps_and_no_less() -> None:
    gates = len(_gates())
    lines = _function("passe").splitlines()
    assert lines[0] == "scoreboard players add @s mj_etape 1"
    end = f"execute if score @s mj_etape matches {LAPS * gates}.. run return run"
    assert f"{end} function {NAME}/arrivee" in lines
    for lap in range(1, LAPS):
        assert f"if score @s mj_etape matches {lap * gates} run " in _function("passe")
    load = _data_pack()["function/charge.mcfunction"]
    assert f"scoreboard players set #portes_ba mj_n {gates}" in load


def test_the_place_is_told_at_each_gate() -> None:
    """The first there reads 1: a count for each stage of the race, set back when it starts."""
    stages = LAPS * len(_gates())
    start = _function("depart")
    for stage in range(1, stages):
        assert f"scoreboard players set #ba_{stage} mj_n 0" in start
    assert "$scoreboard players add #ba_$(etape) mj_n 1" in _function("rang")
    assert "$scoreboard players operation @s mj_ba_rang = #ba_$(etape) mj_n" in _function("rang")


def test_everyone_keeps_their_own_boat() -> None:
    """Out of it, or in the one of somebody else: back to the last gate, in a new one."""
    ride = _function("embarque")
    assert "Invulnerable:1b" in ride
    assert re.search(r"ride @s mount @e\[tag=mj_ba_neuf", ride)
    assert "scoreboard players operation @e[tag=mj_ba_neuf,limit=1] mj_ba = @s mj_ba" in ride
    player = _function("joueur").splitlines()
    look = "on vehicle if score @s mj_ba = #b mj_n"
    out = "if score #ok mj_n matches 0 run return run"
    at = [next(k for k, line in enumerate(player) if part in line) for part in (look, out)]
    assert at == sorted(at)
    assert "mj_pr_faute" in _function("retour")


def test_getting_out_before_the_start_costs_nothing() -> None:
    first = _function("retour").splitlines()[0]
    assert first.startswith("execute if score #bateaux_t mj_n matches ..59 ")
    assert first.endswith("run return run function minijeux:bateaux/embarque")


def test_no_boat_is_left_behind() -> None:
    race = _function("course")
    assert "function minijeux:bateaux/vides" in race
    empty = _function("vides").splitlines()
    assert empty[-1].endswith("run kill @e[type=#minecraft:boat,tag=mj_ba_vide,distance=0..]")
    for name in ("pret", "termine"):
        assert "kill @e[type=#minecraft:boat,tag=mj_ba,distance=0..]" in _function(name)


def test_the_grid_is_closed_until_the_start() -> None:
    """In front and behind: nobody goes round the other way during the countdown."""
    walls = re.findall(r"run fill (.*) pink_stained_glass", _function("depart"))
    opened = re.findall(r"matches 60 run execute in \S+ run fill (.*) air", _function("course"))
    assert len(walls) == 2 and walls == opened


def test_who_has_finished_watches_the_others() -> None:
    assert "function minijeux:bateaux/regarde" in _function("arrivee")
    assert "gamemode spectator @s" in _function("regarde")


def test_the_last_ones_are_brought_out_of_their_boat() -> None:
    assert "tp @s " in _function("perdu")


def test_a_gate_jumped_over_by_a_slow_connection_still_counts() -> None:
    """Boats do two blocks a tick: after a hiccup, one gate may never have been touched."""
    gates = _gates()
    n = len(gates)
    ahead = re.findall(
        r"if score #g mj_n matches (\d+) if entity @s\[x=(\S+?),y=(\S+?),z=(\S+?),"
        r"dx=(\S+?),dy=(\S+?),dz=(\S+?)\] run return run function minijeux:bateaux/saute",
        _function("joueur"),
    )
    assert [int(k) for k, *_ in ahead] == list(range(n))
    for k, (_, *box) in enumerate(ahead):
        assert tuple(map(float, box)) == gates[(k + 1) % n]
    assert _function("saute").splitlines() == [
        "function minijeux:bateaux/passe",
        "execute if entity @s[tag=!mj_arrive] run function minijeux:bateaux/passe",
    ]
