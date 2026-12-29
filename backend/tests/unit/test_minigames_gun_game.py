"""Gun Game: ten weapons, everybody for themselves, on the fights of the duels (ADR 0088)."""

import io
import json
import re
import zipfile
from collections import deque

from test_minigames_create import _data_pack, _players_pack, _settings, drawing

from minecontrol.services.minigames import minigames_bundle

WEAPONS = 10
MELEE = {2, 4, 7, 10}  # those that take a weapon away from who is brought down
SPOT = r"in minijeux:arenes positioned (\S+) (\S+) (\S+) unless entity"


def _function(name: str) -> str:
    return _data_pack()[f"function/gun_game/{name}.mcfunction"]


def _blocks() -> dict[tuple[int, int, int], str]:
    blocks: dict[tuple[int, int, int], str] = {}
    for (x1, y1, z1, x2, y2, z2), block in drawing("gun_game"):
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    blocks[x, y, z] = block
    return blocks


def test_the_game_is_there_and_can_be_tried_alone() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "gun_game")
    assert (game.name, game.category, game.min_players) == ("Gun Game", "PvP", 2)


def test_each_weapon_gives_the_next_one() -> None:
    up = _function("monte")
    first = up.splitlines()[0]  # with the last one, the game is won
    assert first == (
        f"execute if score @s mj_gg_arme matches {WEAPONS}.. run"
        " return run function minijeux:gun_game/gagne"
    )
    assert "scoreboard players add @s mj_gg_arme 1" in up
    given = _function("arme")
    for number in range(1, WEAPONS + 1):
        assert (
            f"execute if score @s mj_gg_arme matches {number} run"
            f" function minijeux:gun_game/arme_{number}" in given
        )
        held = _function(f"arme_{number}")
        assert f"custom_data={{gg:{number}}}" in held
        assert f"experience set @s {number} levels" in held  # its number, where levels are read
    assert f"function/gun_game/arme_{WEAPONS + 1}.mcfunction" not in _data_pack()


def test_only_a_blow_hand_to_hand_takes_a_weapon() -> None:
    loot = _function("butin")
    taking = {
        int(k) for k in re.findall(r"mj_gg_arme matches (\d+) run scoreboard .* #melee", loot)
    }
    assert taking == MELEE
    assert "if score @s mj_gg_arme matches 2.." in loot  # the first one is never lost
    lines = loot.splitlines()
    down = next(k for k, line in enumerate(lines) if "gun_game/descend" in line)
    won = next(k for k, line in enumerate(lines) if "gun_game/monte" in line)
    assert down < won  # the killer's weapon is read before it changes


def test_who_leaves_and_comes_back_gains_nothing() -> None:
    clock = _function("horloge")
    assert "mj_gg_garde = @s mj_gg_arme" in clock
    assert "if score @s mj_gg_garde matches 2.. run scoreboard players remove" in clock
    back = _function("retour")
    assert back.index("function minijeux:gun_game/neuf") < back.index("mj_gg_arme = #a mj_n")
    late = _function("arrive")  # and who comes late starts like the last one
    assert "scoreboard players operation #a mj_n < @a[tag=mj_gun_game,tag=mj_pv] mj_gg_arme" in late


def test_the_shots_stop_at_the_walls_and_name_who_fired() -> None:
    pack = _data_pack()
    walls = set(json.loads(pack["tags/block/gun_game_mur.json"])["values"])
    solid = {f"minecraft:{b.split('[')[0]}" for b in _blocks().values()}
    assert {"minecraft:dark_oak_planks", "minecraft:barrier"} <= solid & walls
    assert not {"minecraft:light", "minecraft:short_grass"} & walls
    for number, kind in ((1, "balle"), (8, "kunai")):
        ray = _function(f"rayon_{number}").splitlines()
        hit = next(k for k, line in enumerate(ray) if f"gun_game/atteint_{number}" in line)
        wall = next(k for k, line in enumerate(ray) if "#minijeux:gun_game_mur" in line)
        assert hit < wall and "tag=!mj_gg_moi" in ray[hit]
        assert re.search(
            rf"damage @s \d+ minijeux:{kind} by @a\[tag=mj_gg_moi,limit=1\]",
            _function(f"atteint_{number}"),
        )


def test_the_fire_balls_never_break_the_map() -> None:
    spared = set(json.loads(_data_pack()["tags/block/carte.json"])["values"])
    placed = set(json.loads(_data_pack()["tags/block/posable.json"])["values"])
    drawn = {f"minecraft:{b.split('[')[0].split('{')[0]}" for b in _blocks().values()}
    assert drawn - {"minecraft:air"} <= spared
    assert not drawn & placed  # or what players place elsewhere would not break any more


def test_everybody_comes_back_far_from_the_others() -> None:
    blocks = _blocks()
    spots = [tuple(map(float, s)) for s in re.findall(SPOT, _function("place_cherche"))]
    straw = [tuple(map(float, s)) for s in re.findall(SPOT, _function("mannequin_cherche"))]
    assert len(spots) == len(set(spots)) == 20
    assert len(straw) >= 12
    for x, y, z in spots + straw:
        cell = (int(x // 1), int(y), int(z // 1))
        for up in (0, 1):
            here = blocks.get((cell[0], cell[1] + up, cell[2]), "air")
            assert here == "air" or here.startswith("light"), cell
    # when everybody is everywhere, one still comes back
    assert (
        len(
            re.findall(r"mj_n matches \d+ in minijeux:arenes run tp @s", _function("place_cherche"))
        )
        == 20
    )


def test_nobody_leaves_the_quarter() -> None:
    """From a spot, going through anything free: the fence closes the quarter on all its sides."""
    blocks = _blocks()

    def free(c: tuple[int, int, int]) -> bool:
        return blocks.get(c, "air").split("[")[0] in ("air", "light", "ladder")

    x, y, z = map(float, re.findall(SPOT, _function("place_cherche"))[0])
    start = (int(x // 1), int(y), int(z // 1))
    top = start[1] + 18
    seen, queue = {start}, deque([start])
    while queue:
        a, b, c = queue.popleft()
        assert abs(a + 7000) <= 36 and abs(c) <= 36, (a, b, c)
        for spot in (
            (a + 1, b, c),
            (a - 1, b, c),
            (a, b, c + 1),
            (a, b, c - 1),
            (a, b + 1, c),
            (a, b - 1, c),
        ):
            if spot not in seen and start[1] - 1 <= spot[1] <= top and free(spot):
                seen.add(spot)
                queue.append(spot)


def test_the_training_wants_each_weapon_once() -> None:
    won = _function("defi_abat")
    lines = won.splitlines()
    assert "gun_game/mannequin" in lines[0]  # another one stands up
    assert (
        f"mj_gg_arme matches {WEAPONS}.. run return run function minijeux:gun_game/defi_gagne"
        in won
    )
    load = _data_pack()["function/charge.mcfunction"]
    assert "scoreboard objectives add mj_record_gun dummy" in load
    assert "execute if score #gun_game_seul mj_n matches 1 run return 0" in _function("gagne")


def test_the_best_weapon_wins_when_time_is_up() -> None:
    rank = _function("rang")
    assert "mj_gg_rang = @s mj_gg_arme" in rank
    assert "mj_gg_rang *= #1000 mj_n" in rank and "mj_gg_rang += @s mj_pv_tues" in rank
    assert "minijeux:gun_game/rang" in _function("temps_ecoule")
    assert "add mj_pv_classe" in _function("classe")
    assert (
        "mj_me_gun_game > @s mj_pv_tues"
        in _data_pack()["function/profil/compte_gun_game.mcfunction"]
    )


def test_the_weapons_have_their_model() -> None:
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as archive:
        names = set(archive.namelist())
    for name in ("arquebuse", "kunai", "eventail"):
        assert f"assets/minijeux/items/{name}.json" in names
        assert f"assets/minijeux/models/item/{name}.json" in names
    held = "".join(_function(f"arme_{k}") for k in range(1, WEAPONS + 1))
    assert set(re.findall(r'item_model="minijeux:(\w+)"', held)) == {
        "arquebuse",
        "kunai",
        "eventail",
    }


def test_the_arena_lets_players_fight_and_break_nothing() -> None:
    arena = _settings("ArenaSpleef/arenas/gun_game.yml")
    assert arena["team-options"]["team-amount"] == "1+"
    assert arena["lives"] == {"enabled": True, "amount": 100000}
    playing = arena["phases"]["ingame"]["options"]
    assert {"damage-players{option=always}", "damage-entities{option=always}"} <= set(playing)
    assert not any("block-break" in option for option in playing)


def test_the_loser_of_the_last_blow_reads_who_won() -> None:
    """Every game ends with a death: that player goes above the map without another title."""
    over = _function("apres")
    assert "function minijeux:gun_game/repose" in over and "regarde" not in over
    assert "title" not in _function("repose")


def test_no_item_has_an_empty_component() -> None:
    """The game refuses the whole function: whoever reached that weapon would keep the last one."""
    wrong = [
        name
        for name, text in _data_pack().items()
        if name.endswith(".mcfunction") and re.search(r"\w\[,|,,\w|,\]\}? ", text)
    ]
    assert not wrong
