"""The elytra race: two laps through the rings of two giant landscapes (ADR 0087)."""

import io
import json
import math
import re
import zipfile

import pytest
from test_minigames_create import _data_pack, _players_pack, drawing

from minecontrol.services.minigames import minigames_bundle

MAPS = ("elytres", "elytres_m2")
LAPS = 2
AIRY = ("air", "water", "petals", "short_grass", "fern", "lantern", "light[", "vines")


def _function(arena: str, name: str) -> str:
    return _data_pack()[f"function/{arena}/{name}.mcfunction"]


def _rings(arena: str) -> list[tuple[float, float, float, float]]:
    """The middle of each ring and how far from it one is through, in the order of the race."""
    rings: list[tuple[float, float, float, float]] = []
    while f"function/{arena}/vers_{len(rings)}.mcfunction" in _data_pack():
        found = re.search(
            r"^execute positioned (\S+) (\S+) (\S+) if entity @s\[distance=\.\.(\S+?)\]"
            rf" run return run function minijeux:{arena}/passe_{len(rings)}$",
            _function(arena, f"vers_{len(rings)}"),
            re.M,
        )
        assert found
        x, y, z, near = map(float, found.groups())
        rings.append((x, y, z, near))
    return rings


def _missed(arena: str, k: int) -> tuple[float, float, float, float] | None:
    """The ball of air behind a ring: who is in it went past the ring."""
    found = re.search(
        rf"positioned (\S+) (\S+) (\S+) if entity @s\[distance=\.\.(\S+?)\]"
        rf" run return run function minijeux:{arena}/manque$",
        _function(arena, f"vers_{k}"),
        re.M,
    )
    if not found:
        return None
    x, y, z, wide = map(float, found.groups())
    return x, y, z, wide


def _pushes() -> list[tuple[int, list[float], list[float], float]]:
    """What the wings do: the score that asks for a push, its direction, scale and strength."""
    effects = json.loads(_data_pack()["enchantment/elan.json"])["effects"]["minecraft:tick"]
    out = []
    for one in effects:
        assert one["effect"]["type"] == "minecraft:apply_impulse"
        push = one["effect"]
        out.append(
            (
                one["requirements"]["scores"]["mj_el_elan"],
                push["direction"],
                push["coordinate_scale"],
                push["magnitude"],
            )
        )
    return out


def _speed(ask: int, pitch: float) -> tuple[float, float]:
    """(forwards, upwards) given to who looks « pitch » degrees down: the game's own formula."""
    p = math.radians(pitch)
    forward = (math.cos(p), -math.sin(p))  # the axis of the look, then the one over the head
    over = (math.sin(p), math.cos(p))
    flat = up = 0.0
    for score, (_, above, ahead), (scale, high, _), strength in _pushes():
        if score == ask:
            flat += (ahead * forward[0] + above * over[0]) * scale * strength
            up += (ahead * forward[1] + above * over[1]) * high * strength
    return flat, up


def test_the_race_is_a_game_one_can_try_alone_on_two_maps() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "elytres")
    assert (game.name, game.min_players) == ("Course en élytres", 1)
    assert all(len(_rings(arena)) >= 15 for arena in MAPS)
    first, second = (_rings(arena)[0] for arena in MAPS)
    assert abs(first[0] - second[0]) > 500  # nobody sees the other landscape


@pytest.mark.parametrize("arena", MAPS)
def test_nothing_stands_in_a_ring_nor_right_after_it(arena: str) -> None:
    boxes = [box for box, block in drawing(arena) if not any(name in block for name in AIRY)]
    for k, (x, y, z, _) in enumerate(_rings(arena)):
        for x1, y1, z1, x2, y2, z2 in boxes:
            near = math.dist(
                (x, y, z),
                (
                    min(max(x, x1), x2 + 1),
                    min(max(y, y1), y2 + 1),
                    min(max(z, z1), z2 + 1),
                ),
            )
            assert near > 4, (k, (x1, y1, z1))


@pytest.mark.parametrize("arena", MAPS)
def test_a_missed_ring_is_told_only_to_who_went_past_it(arena: str) -> None:
    rings = _rings(arena)
    balls = 0
    for k, (x, y, z, near) in enumerate(rings):
        ball = _missed(arena, k)
        if ball is None:
            continue
        balls += 1
        assert math.dist(ball[:3], (x, y, z)) > ball[3] + near  # not while crossing the ring
        before = rings[k - 1][:3]  # nor when one leaves from the ring before
        assert math.dist(ball[:3], before) > ball[3]
    assert balls >= 12


@pytest.mark.parametrize("arena", MAPS)
def test_who_comes_back_starts_from_the_last_ring_with_its_push(arena: str) -> None:
    rings = _rings(arena)
    for k, (x, y, z, _) in enumerate(rings):
        back = _function(arena, f"retour_{k}")
        found = re.search(r"^tp @s (\S+) (\S+) (\S+) (\S+) 0$", back, re.M)
        assert found
        assert math.dist(tuple(map(float, found.groups()[:3])), (x, y, z)) < 1
        given = re.search(r"mj_el_pret (\d)$", back, re.M)
        assert given and 1 <= int(given[1]) <= 6
    back = _function(arena, "retour")
    assert "scoreboard players remove #g mj_n 1" in back
    assert (
        f"if score @s mj_etape matches 0 run return run function minijeux:{arena}/retour_depart"
        in back
    )


@pytest.mark.parametrize("arena", MAPS)
def test_two_laps_through_every_ring(arena: str) -> None:
    n = len(_rings(arena))
    assert f"#portes_{arena} mj_n {n}\n" in _data_pack()["function/charge.mcfunction"]
    passed = _function(arena, "passe")
    assert f"if score @s mj_etape matches {LAPS * n}.. run" in passed


def test_the_pushes_are_the_same_whatever_one_looks_at() -> None:
    """A wind lifts and a shaft throws straight up, even for who looks down or at the sky."""
    slopes = ((-80, 0), (-50, 1), (-20, 2), (0, 2), (20, 2), (50, 3), (80, 4))
    for pitch, slope in slopes:
        ahead, up = _speed(30 + slope, pitch)
        assert 0 <= ahead < 2 and 1.3 < up < 2.1, pitch
        ahead, up = _speed(40 + slope, pitch)
        assert abs(ahead) < 0.01 and 1.7 < up < 2.6, pitch
        for wind in (50, 60):  # out of a shaft, and from a wind one comes back to
            ahead, up = _speed(wind + slope, pitch)
            assert 0 <= ahead < 3.4 and 1.3 < up < 2.6, (wind, pitch)
    start, gold, again = (_speed(ask, 0) for ask in (1, 2, 3))
    assert all(abs(up) < 0.01 for _, up in (start, gold, again))  # where one looks
    # a golden ring adds to the speed one has; who comes back to a ring has none
    assert 0.4 < gold[0] < 1 < start[0] < again[0] < 2.5


@pytest.mark.parametrize("arena", MAPS)
def test_out_of_a_shaft_one_is_turned_to_the_way_out(arena: str) -> None:
    """The push goes where one looks, and in a shaft one looks anywhere."""
    top = [
        text
        for k in range(30)
        if "souffle_5" in (text := _data_pack().get(f"function/{arena}/passe_{k}.mcfunction", ""))
    ]
    middle = r"p set value \{x: -?[\d.]+d, z: -?[\d.]+d\}"  # away from the walls before the push
    assert re.search(middle, top[0])
    assert len(top) == 1  # out of a shaft: turned to the way out before the push
    assert top[0].index("fige") < top[0].index("rotate @s") < top[0].index("souffle_5")


@pytest.mark.parametrize("arena", MAPS)
def test_a_push_lasts_one_tick(arena: str) -> None:
    assert _function(arena, "joueur").splitlines()[0] == "scoreboard players set @s mj_el_elan 0"


@pytest.mark.parametrize("arena", MAPS)
def test_the_key_to_crouch_is_read_in_flight(arena: str) -> None:
    """Who glides never has the pose of who crouches: only the key tells it."""
    key = json.loads(_data_pack()["predicate/el_accroupi.json"])
    assert key["predicate"]["type_specific"]["input"] == {"sneak": True}
    flight = _function(arena, "joueur")
    assert "is_sneaking" not in flight
    assert f"if predicate minijeux:el_accroupi run return run function minijeux:{arena}/retour" in (
        flight
    )


@pytest.mark.parametrize("arena", MAPS)
def test_who_lands_or_falls_in_the_water_comes_back(arena: str) -> None:
    shut = _function(arena, "ferme")
    again = f"run return run function minijeux:{arena}/retour"
    assert re.search(rf"is_on_ground:true.*{again}$", shut, re.M)
    for wet in ("water", "lava"):
        assert f"execute if block ~ ~ ~ {wet} {again}" in shut


@pytest.mark.parametrize("arena", MAPS)
def test_the_wings_go_with_the_race(arena: str) -> None:
    worn = _function(arena, "ailes")
    assert worn.count("item replace entity @s armor.chest with elytra[") == 8
    assert "unbreakable={}" in worn and '"minecraft:binding_curse":1' in worn
    off = _function(arena, "range")
    assert "item replace entity @s armor.chest with air" in off
    assert "effect clear @s slow_falling" in off
    # who leaves, by any way, and who has arrived
    assert f"function minijeux:{arena}/range" in _function(arena, "sort")
    assert f"function minijeux:{arena}/range" in _function(arena, "regarde")
    assert (
        f"if entity @s[tag=mj_{arena}] run function minijeux:{arena}/sort"
        in (_data_pack()["function/sort.mcfunction"])
    )


def test_the_wings_are_ours() -> None:
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as pack:
        names = set(pack.namelist())
        worn = json.loads(pack.read("assets/minijeux/equipment/aile.json"))
    assert worn["layers"]["wings"][0]["texture"] == "minijeux:aile"
    assert "assets/minijeux/textures/entity/equipment/wings/aile.png" in names


def test_the_large_maps_do_not_stay_loaded() -> None:
    """Each covers 900 chunks: they are kept while they are drawn, then only their start is."""
    done = _data_pack()["function/fini.mcfunction"]
    for x in (-5000, -6000):
        kept = [
            tuple(map(int, found))
            for found in re.findall(r"forceload add (-?\d+) (-?\d+) (-?\d+) (-?\d+)", done)
            if abs(int(found[0]) - x) < 300
        ]
        assert len(kept) == 1
        x1, z1, x2, z2 = kept[0]
        assert (x2 - x1) * (z2 - z1) < 10_000
        gone = [
            tuple(map(int, found))
            for found in re.findall(r"forceload remove (-?\d+) (-?\d+) (-?\d+) (-?\d+)", done)
            if abs(int(found[0]) - x) < 300
        ]
        load = _data_pack()["function/construire.mcfunction"]
        assert gone
        for box in gone:
            assert "forceload add {} {} {} {}".format(*box) in load
