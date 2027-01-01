"""The elytra race: two laps through the rings of six giant landscapes (ADR 0087, 0097)."""

import io
import json
import math
import re
import zipfile
from itertools import pairwise, product

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack, _players_pack, balconies, drawing

MAPS = ("elytres", *(f"elytres_m{k}" for k in range(2, 7)))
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


def _missed(arena: str, k: int) -> tuple[float, float, float, float, float] | None:
    """The column of air behind a ring, for who went past it: x, z, radius, bottom, height."""
    found = re.search(
        rf"^execute if entity @s\[y=(\S+?),dy=(\S+?)\] positioned (\S+) ~ (\S+)"
        rf" if entity @s\[distance=\.\.(\S+?)\] run return run function minijeux:{arena}/manque$",
        _function(arena, f"vers_{k}"),
        re.M,
    )
    if not found:
        return None
    low, tall, x, z, wide = map(float, found.groups())
    return x, z, wide, low, tall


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


def test_the_race_is_a_game_one_can_try_alone_on_six_maps() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "elytres")
    assert (game.name, game.min_players) == ("Course en élytres", 1)
    assert all(len(_rings(arena)) >= 15 for arena in MAPS)
    places = sorted(_rings(arena)[0][0] for arena in MAPS)
    assert all(b - a > 500 for a, b in pairwise(places))  # nobody sees the other landscapes


@pytest.mark.parametrize("arena", MAPS)
def test_nothing_stands_in_a_ring_nor_right_after_it(arena: str) -> None:
    boxes = []
    alone = set()  # single blocks, looked up around each ring: there are a million of them
    for box, block in drawing(arena):
        if any(name in block for name in AIRY):
            continue
        if box[:3] == box[3:]:
            alone.add(tuple(box[:3]))
        else:
            boxes.append(box)
    for k, (x, y, z, _) in enumerate(_rings(arena)):
        near = [range(math.floor(c) - 5, math.floor(c) + 6) for c in (x, y, z)]
        boxes_here = [(*spot, *spot) for spot in product(*near) if spot in alone]
        for x1, y1, z1, x2, y2, z2 in [*boxes, *boxes_here]:
            far = math.dist(
                (x, y, z),
                (
                    min(max(x, x1), x2 + 1),
                    min(max(y, y1), y2 + 1),
                    min(max(z, z1), z2 + 1),
                ),
            )
            assert far > 4, (k, (x1, y1, z1))


@pytest.mark.parametrize("arena", MAPS[2:])
def test_no_sand_nor_gravel_hangs_over_nothing(arena: str) -> None:
    loose = re.compile(r"minecraft:(gravel|(red_)?sand|\w+_concrete_powder|(\w+_)?anvil)\b")
    boxes, under = [], set()
    for box, block in drawing(arena):
        if any(name in block for name in ("air", "water", "lava")):
            continue
        boxes.append(box)
        if loose.search(block if ":" in block else f"minecraft:{block}"):
            x1, y1, z1, x2, _, z2 = box
            under |= set(product(range(x1, x2 + 1), (y1 - 1,), range(z1, z2 + 1)))
    for x1, y1, z1, x2, y2, z2 in boxes:
        if (x1, y1, z1) == (x2, y2, z2):
            under.discard((x1, y1, z1))
        else:
            under = {
                (x, y, z)
                for x, y, z in under
                if not (x1 <= x <= x2 and y1 <= y <= y2 and z1 <= z <= z2)
            }
    assert not under, (len(under), min(under))


@pytest.mark.parametrize("arena", MAPS)
def test_a_missed_ring_is_told_only_to_who_went_past_it(arena: str) -> None:
    rings = _rings(arena)
    told = 0
    for k, (x, y, z, near) in enumerate(rings):
        column = _missed(arena, k)
        if column is None:
            continue
        told += 1
        cx, cz, wide, low, tall = column
        assert math.dist((cx, cz), (x, z)) > wide + near  # not while crossing the ring
        before = rings[k - 1]  # nor when one leaves from the ring before
        assert math.dist((cx, cz), (before[0], before[2])) > wide
        # who passes far over the ring, carried by their speed, must not look for it for ever
        assert low <= y - 50 and y + 50 <= low + tall
    assert told >= 12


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


@pytest.mark.parametrize("arena", MAPS)
def test_the_next_ring_sparkles_where_it_stands(arena: str) -> None:
    """The points of a ring are written once by kind: each map only tells where they go."""
    shown = _function(arena, "guide").splitlines()[2:]
    rings = _rings(arena)
    assert len(shown) == len(rings)
    for k, (line, (x, y, z, _)) in enumerate(zip(shown, rings, strict=True)):
        found = re.fullmatch(
            rf"execute if score #g mj_n matches {k} positioned (\S+) (\S+) (\S+) rotated (\S+) 0"
            r" run return run function minijeux:elytre/guide_(or|vent|cime|puits)",
            line,
        )
        assert found
        assert math.dist(tuple(map(float, found.groups()[:3])), (x, y, z)) < 0.1
        points = _data_pack()[f"function/elytre/guide_{found[5]}.mcfunction"].splitlines()
        assert len(points) == 14 and all(point.endswith(" force @s") for point in points)


def test_the_pushes_are_the_same_whatever_one_looks_at() -> None:
    """A wind only lifts, even for who looks down or at the sky."""
    for pitch, slope in ((-80, 0), (-50, 1), (-20, 2), (0, 2), (20, 2), (50, 3), (80, 4)):
        ahead, up = _speed(30 + slope, pitch)
        assert abs(ahead) < 0.15 and 0.2 < up < 0.4, pitch
        ahead, up = _speed(40 + slope, pitch)  # and holds who climbs over the next ring
        assert abs(ahead) < 0.25 and -0.7 < up < -0.35, pitch
    start, gold, again, wind, over = (_speed(ask, 0) for ask in (1, 2, 3, 4, 5))
    assert all(abs(up) < 0.01 for _, up in (start, gold, again, wind, over))  # where one looks
    # a golden ring adds to the speed one has; who comes back to a ring has none
    assert 0.4 < gold[0] < 1 < start[0] < again[0] < 2.5
    assert 0.2 < wind[0] < 0.7 < over[0]


def _winds(arena: str) -> dict[int, tuple[int, int]]:
    """Ring -> how high its wind carries (hundredths of a block), and how fast (for two ticks)."""
    out = {}
    for k in range(len(_rings(arena))):
        text = _function(arena, f"passe_{k}")
        high = re.search(r"^scoreboard players set @s mj_el_haut (\d+)$", text, re.M)
        fast = re.search(r"^scoreboard players set @s mj_el_vite (\d+)$", text, re.M)
        if high and int(high[1]):
            assert fast
            out[k] = int(high[1]), int(fast[1])
    return out


@pytest.mark.parametrize("arena", MAPS)
def test_a_wind_carries_as_high_as_the_next_ring_and_no_higher(arena: str) -> None:
    """One single push threw too high in the open, and not high enough in a shaft."""
    rings, winds = _rings(arena), _winds(arena)
    assert len(winds) >= 6
    for k, (high, fast) in winds.items():
        assert -5 <= high / 100 - rings[k + 1][1] <= 0
        assert high / 100 > rings[k][1]
        assert 60 <= fast <= 360
        assert f"scoreboard players set @s mj_el_haut {high}" in _function(arena, f"retour_{k}")
    lift = _function(arena, "porte").splitlines()
    high_enough = next(k for k, line in enumerate(lift) if "mj_n >= @s mj_el_haut" in line)
    calm = next(k for k, line in enumerate(lift) if "mj_n >= @s mj_el_vite" in line)
    push = next(k for k, line in enumerate(lift) if "mj_el_elan 3" in line)
    assert high_enough < calm < push  # high enough, or fast enough: no push
    assert lift[high_enough].endswith(f"run return run function minijeux:{arena}/retient")
    held = _function(arena, "retient").splitlines()  # only who still climbs
    assert re.fullmatch(r"execute unless score #vy mj_n matches \d+\.\. run return 0", held[0])
    assert all("mj_el_elan 4" in line for line in held[1:]) and len(held) == 6
    # a ring that has no wind, and the way back, end the one before
    assert "scoreboard players set @s mj_el_haut 0" in _function(arena, "passe_0").splitlines()
    assert "scoreboard players set @s mj_el_haut 0" in _function(arena, "retour").splitlines()


@pytest.mark.parametrize("arena", MAPS)
def test_who_watches_can_leave_the_waiting_room(arena: str) -> None:
    """Out of the box of their arena, spectators come back to the room: it must be inside."""
    (known,) = [one for one in balconies() if one["i"] == arena]
    box = [known[k] for k in "xyzlhl"]
    room = list(map(float, known["b"].split()[:3]))
    assert all(low < at < low + size for low, at, size in zip(box[:3], room, box[3:], strict=True))
    for ring in _rings(arena):
        assert box[1] < ring[1] - 9 and ring[1] + 9 < box[1] + box[4]


@pytest.mark.parametrize("arena", MAPS)
def test_out_of_a_shaft_one_is_turned_to_the_way_out(arena: str) -> None:
    """The push goes where one looks, and in a shaft one looks anywhere."""
    top = [
        text
        for k in range(30)
        if "mj_el_elan 5"
        in (text := _data_pack().get(f"function/{arena}/passe_{k}.mcfunction", ""))
    ]
    middle = r"p set value \{x: -?[\d.]+d, z: -?[\d.]+d\}"  # away from the walls before the push
    if arena == "elytres_m5":  # around the bonsai, the winds blow in the open
        assert not top
        return
    assert re.search(middle, top[0])
    assert len(top) == 1  # out of a shaft: turned to the way out before the push
    assert top[0].index("fige") < top[0].index("rotate @s") < top[0].index("mj_el_elan 5")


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
def test_a_slow_connection_is_given_time_after_coming_back(arena: str) -> None:
    """A teleport leaves the player "on the ground" for the server until their game has answered it.

    Taken for a landing, it brought them back at each tick: with 60 ms of delay, the wings could
    never open again.
    """
    shut = _function(arena, "ferme").splitlines()
    landed = next(k for k, line in enumerate(shut) if line.endswith(f"minijeux:{arena}/retour"))
    ground = [k for k, line in enumerate(shut) if "is_on_ground:true" in line]
    waits = next(k for k in ground if shut[k].endswith("run return 0"))
    assert "if score @s mj_el_pret matches 1.." in shut[waits]
    assert "if score @s mj_el_sol matches ..19" in shut[waits]
    assert waits < next(k for k in ground if shut[k].endswith("/retour"))
    # the water is looked at before: it is where one is, whatever the connection
    assert "water" in shut[landed] and landed < waits
    # counted again from each return, and as soon as one is in the air
    assert "scoreboard players set @s mj_el_sol 0" in _function(arena, "retour").splitlines()
    assert any(
        line.startswith("execute unless predicate")
        and "is_on_ground:true" in line
        and line.endswith("run scoreboard players set @s mj_el_sol 0")
        for line in shut
    )
    assert "scoreboard players reset @s mj_el_sol" in _function(arena, "sort")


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
    """Each covers 900 chunks: only their start is loaded by itself, and when somebody comes."""
    awake = _data_pack()["function/veille/remise.mcfunction"]
    for x in (-5000, -6000, -12600, -13600, -14600, -15600):
        strips = re.findall(r'\{"x":(-?\d+),"z":(-?\d+),"u":(-?\d+),"v":(-?\d+)\}', awake)
        near = [tuple(map(int, s)) for s in strips if abs(int(s[0]) - x) < 300]
        assert 0 < sum((z2 - z1) // 16 + 1 for _, z1, _, z2 in near) < 50
