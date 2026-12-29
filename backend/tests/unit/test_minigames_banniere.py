"""Vol de bannière: two forts, a banner in each, three ways and a tunnel between them (ADR 0090)."""

import re
from collections import deque
from functools import cache

from test_minigames_create import _data_pack, _settings, drawing

from minecontrol.services.minigames import minigames_bundle

ROOMS = ("banniere", "banniere_s2", "banniere_s3")
Spot = tuple[int, int, int]
# What a body goes through
SOFT = (
    "air", "petals", "light", "short_grass", "fern", "leaf_litter", "snow",
    "banner",
)  # fmt: skip
# What nobody stands on
NO_FLOOR = ("lantern", "chain", "fence", "wall", "leaves", "water", "bamboo", "vines")


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _soft(block: str) -> bool:
    name = block.split("[")[0]
    return name != "snow_block" and any(word in name for word in SOFT) and "stained" not in name


@cache
def _blocks() -> dict[Spot, str]:
    blocks: dict[Spot, str] = {}
    for (x1, y1, z1, x2, y2, z2), block in drawing("banniere"):
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    blocks[x, y, z] = block  # around 0: the drawing serves all the rooms
    return blocks


def _homes(room: str) -> dict[int, tuple[int, ...]]:
    """Where the banner of each team stands."""
    out = {}
    for team in (1, 2):
        found = re.search(r"setblock (-?\d+) (\d+) (-?\d+) ", _function(f"{room}/rentre_{team}"))
        assert found is not None
        out[team] = tuple(map(int, found.groups()))
    return out


def _reach(start: Spot, closed: frozenset[Spot] = frozenset()) -> set[Spot]:
    blocks = _blocks()

    def free(p: Spot) -> bool:
        return _soft(blocks.get(p, "air"))

    seen, todo = {start}, deque([start])
    while todo:
        x, y, z = todo.popleft()
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for h in (1, 0, -1, -2, -3):
                p = (x + a, y + h, z + b)
                under = blocks.get((p[0], p[1] - 1, p[2]), "air")
                if _soft(under) or any(word in under for word in NO_FLOOR):
                    continue
                way = all(free((p[0], k, p[2])) for k in range(p[1], max(y, p[1]) + 2))
                if way and (h < 1 or free((x, y + 2, z))) and p not in seen and p not in closed:
                    seen.add(p)
                    todo.append(p)
    return seen


def test_the_game_is_there_and_can_be_tried_alone() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "banniere")
    assert (game.name, game.category) == ("Vol de bannière", "PvP")
    assert game.min_players == 2
    for room in ROOMS:
        teams = _settings(f"ArenaSpleef/arenas/{room}.yml")["team-options"]
        assert teams["team-amount"] == "1+"


def test_the_two_forts_are_the_same_but_for_the_season() -> None:
    """Same steps, same walls, same cover: only what the blocks are made of changes."""
    solid = {
        p
        for p, b in _blocks().items()
        if not (_soft(b) or "water" in b) and abs(p[0]) <= 64 and p[1] >= 95
    }
    playground = {p for p in solid if abs(p[2]) <= 32 and p[1] <= 120}
    assert len(playground) > 10_000
    assert playground == {(-x, y, z) for x, y, z in playground}


def test_four_ways_lead_from_one_banner_to_the_other() -> None:
    one, two = _homes("banniere").values()
    middle = (one[0] + two[0]) // 2

    def foot(x: int) -> Spot:
        floors = (y for y in range(108, 99, -1) if not _soft(_blocks().get((x, y - 1, 0), "air")))
        return x, next(floors), 0

    start, end = foot(one[0] - middle + 5), foot(two[0] - middle - 5)
    assert end in _reach(start)
    bridge = frozenset(
        (x, y, z) for x in range(-1, 2) for y in range(99, 106) for z in range(-4, 5)
    )
    log = frozenset((x, y, z) for x in range(-1, 2) for y in range(105, 110) for z in (-21, -20))
    stones = frozenset((x, y, z) for x in range(-6, 7) for y in (100, 101) for z in range(17, 24))
    for closed in (bridge | stones, log | stones):  # by the ridge alone, by the bridge alone
        assert end in _reach(start, closed)
    # the tunnel leads into the fort when its gate and its walls are held
    held = frozenset(
        (x, y, z) for x in (-30, -29, -28) for y in range(98, 112) for z in range(-14, 15)
    )
    held |= frozenset(
        (x, y, z) for x in range(-54, -27) for y in range(104, 112) for z in (-12, 12)
    )
    inside = _reach((-20, 101, 1), held)
    assert start in inside or any(x < -36 and abs(z) < 10 and y == 101 for x, y, z in inside)


def test_a_banner_is_in_one_place_at_a_time() -> None:
    for room in ROOMS:
        for team, dye in ((1, "red"), (2, "blue")):
            home = _function(f"{room}/rentre_{team}")
            assert f"scoreboard players set #{room}_ban_{team} mj_n 0" in home
            assert f"kill @e[type=item_display,tag=mj_et_{room}_{team}]" in home
            assert f"{dye}_banner[" in home
            taken = _function(f"{room}/prend_{team}")
            assert taken.startswith(
                f"execute if score #{room}_ban_{team} mj_n matches 1 run return 0"
            )
            assert re.search(r"matches 0 in minijeux:arenes run setblock \S+ \S+ \S+ air", taken)
            assert f"kill @e[type=item_display,tag=mj_et_{room}_{team}]" in taken
            assert f"tag @s add mj_et_p{team}" in taken
            assert f"armor.head with {dye}_banner" in taken


def test_a_thief_who_dies_leaves_the_banner_there() -> None:
    for room in ROOMS:
        death = _function(f"{room}/tue").splitlines()
        for team in (1, 2):
            line = (
                f"execute if entity @s[tag=mj_et_p{team}] at @s"
                f" run function minijeux:{room}/lache_{team}"
            )
            assert death.index(line) < 2  # before anything moves them
            left = _function(f"{room}/lache_{team}")
            assert f"tag @s remove mj_et_p{team}" in left
            assert "movement_speed modifier remove minijeux:banniere" in left
            assert (
                "if score #vide mj_n matches 0 run return run"
                f" function minijeux:{room}/tombe_{team}" in left
            )
            assert left.rstrip().endswith(f"function minijeux:{room}/rentre_{team}")
            landing = _function(f"{room}/tombe_{team}")
            assert f"scoreboard players set #{room}_ban_{team} mj_n 2" in landing
            assert "summon item_display" in landing


def test_who_leaves_with_a_banner_gives_it_back() -> None:
    for room in ROOMS:
        assert "tag @s remove mj_et_p1" in _function(f"{room}/rend")
        assert "movement_speed modifier remove minijeux:banniere" in _function(f"{room}/rend")
        for team in (1, 2):
            watch = _function(f"{room}/veille_{team}")
            assert (
                f"matches 1 unless entity @a[tag=mj_{room},tag=mj_pv,tag=mj_et_p{team}]"
                f" run return run function minijeux:{room}/perdue_{team}" in watch
            )


def test_one_scores_only_with_ones_own_banner_at_home() -> None:
    for room in ROOMS:
        homes = _homes(room)
        for team, thief in ((1, 2), (2, 1)):
            back = _function(f"{room}/rapporte_{team}").splitlines()
            assert back[0] == (
                f"execute unless score #{room}_ban_{thief} mj_n matches 0"
                f" run return run function minijeux:{room}/patience"
            )
            assert back[-1] == f"function minijeux:{room}/point_{thief}"
            # on the terrace of the thief, not on that of the banner
            line = next(
                line
                for line in _function(f"{room}/veille_{team}").splitlines()
                if f"/rapporte_{team}" in line
            )
            spot = re.search(r"positioned (\S+) (\S+) (\S+)", line)
            assert spot is not None
            assert float(spot[1]) == homes[thief][0] + 0.5
        assert "matches 3.. run return run" in _function(f"{room}/point_1")


def test_the_rooms_do_not_share_their_banners() -> None:
    every = {spot for room in ROOMS for spot in _homes(room).values()}
    assert len(every) == 6


def test_the_training_ends_when_the_banner_is_home() -> None:
    assert "run return run scoreboard players set #banniere_fait mj_n 1" in _function(
        "banniere/rapporte_2"
    )
    turn = _function("banniere/defi")
    assert (
        "execute if score #banniere_fait mj_n matches 1 run"
        " scoreboard players set #banniere_reste mj_n 0" in turn
    )
    again = _function("banniere/cibles")
    for team in (1, 2):
        assert f"function minijeux:banniere/rentre_{team}" in again
