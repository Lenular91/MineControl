"""Kamikakushi, the horror adventure of the minigames server (ADR 0076)."""

import json
import re
import zipfile
from io import BytesIO

import pytest
from test_minigames_create import _data_pack, _players_pack, _settings

GAME = "kamikakushi"
PERIOD = 44  # blocks of the path that repeats itself


def _function(name: str) -> str:
    return _data_pack()[f"function/{GAME}/{name}.mcfunction"]


def _all() -> dict[str, str]:
    home = f"function/{GAME}/"
    return {k.removeprefix(home)[:-11]: v for k, v in _data_pack().items() if k.startswith(home)}


def test_every_function_exists() -> None:
    """A call to a missing function stops the story without a word."""
    pack = _data_pack()
    for name, text in _all().items():
        for called in re.findall(r"function minijeux:([\w/]+)", text):
            assert f"function/{called}.mcfunction" in pack, (name, called)


def test_the_story_goes_from_one_scene_to_the_next() -> None:
    """Each scene is entered from the one before, and the last one ends the game."""
    functions = _all()
    scenes = sorted(int(k[6:]) for k in functions if k.startswith("scene_"))
    assert scenes == list(range(1, 13))
    begun = {k: set[int]() for k in scenes}
    for k in scenes:
        todo, seen = [f"scene_{k}"], set[str]()
        while todo:
            name = todo.pop()
            if name in seen or name.startswith("acte_"):
                continue
            seen.add(name)
            begun[k] |= {int(n) for n in re.findall(rf"{GAME}/acte_(\d+)", functions[name])}
            todo += re.findall(rf"function minijeux:{GAME}/(\w+)", functions[name])
    touched = {int(n) for n in re.findall(rf"{GAME}/acte_(\d+)", functions["pupitre"])}
    assert 4 in touched  # the desk of the driver starts the fourth
    assert 3 in {int(n) for n in re.findall(rf"{GAME}/acte_(\d+)", functions["valise_5"])}
    for k in (1, 4, 5, 6, 7, 8, 9, 10, 11):
        assert k + 1 in begun[k], k
    assert f"function minijeux:{GAME}/fin" in functions["scene_12"]


def test_nobody_feels_the_seams() -> None:
    """Down from the train that rides, back by one turn of the path: always a relative move."""
    down = re.findall(r"tp @s (\S+) (\S+) (\S+)$", _function("descend"), re.M)
    assert down == [("~", "~-48", "~")]
    moves = re.findall(
        r"tp @s (\S+) (\S+) (\S+)$", _function("tourne") + _function("bifurque"), re.M
    )
    assert {(x, y) for x, y, _ in moves} == {("~", "~")}
    assert {z for _, _, z in moves} == {f"~{PERIOD}", f"~-{PERIOD}"}


def test_the_path_opens_when_every_lamp_is_out() -> None:
    loop = _function("scene_7")
    count = next(line for line in loop.splitlines() if "store result score #lampes" in line)
    assert "mj_km_lampe=1" in count
    # one lamp is enough to start again from zero
    again = "run scoreboard players set #kamikakushi_noir mj_n 0"
    assert f"execute if score #lampes mj_n matches 1.. {again}" in loop
    assert re.search(r"_noir mj_n matches (\d+)\.\. run function \S+/acte_8", loop)


def test_nobody_stays_in_the_loop_for_ever() -> None:
    """After a few turns the game says plainly what to do, and says it again at each turn."""
    last = [line for line in _function("passage").splitlines() if "matches 7.." in line]
    assert last
    name = last[0].rsplit("/", 1)[1]
    assert "éteignez toutes les lampes" in _function(name).lower()


def test_she_counts_one_more_than_there_are_players() -> None:
    begin = _function("commence")
    assert "store result score #kamikakushi_jusque mj_n if entity @a[tag=mj_km_vivant]" in begin
    assert "scoreboard players add #kamikakushi_jusque mj_n 1" in begin
    said = re.findall(r"_nb mj_n matches (\d+) run function \S+/chiffre_(\d+)", _function("compte"))
    low = int(re.findall(r"_jusque mj_n matches \.\.(\d+) run", begin)[0]) + 1
    high = int(re.findall(r"_jusque mj_n matches (\d+)\.\. run", begin)[0]) - 1
    assert [int(a) for a, _ in said] == list(range(1, high + 1))
    assert 3 <= low <= high


def test_she_only_takes_who_moves_or_has_a_light() -> None:
    look = _function("regarde_un").splitlines()
    assert [line for line in look if line.endswith("/vu")] == [
        "execute if score @s mj_km_lampe matches 1 run return run function minijeux:kamikakushi/vu",
        "execute if predicate minijeux:km_bouge run function minijeux:kamikakushi/vu",
    ]
    # and there is a moment to stop: her look starts some ticks after she turned round
    looks = r"_ht mj_n matches (\d+)\.\. as @a\S+ at @s run function \S+/regarde_un"
    start = re.search(looks, _function("regarde_tous"))
    assert start
    assert int(start[1]) >= 8


def test_caught_together_one_starts_again_and_loses_nothing() -> None:
    judge = _function("juge")
    assert f"function minijeux:{GAME}/recommence" in judge
    assert "perdu" not in judge.replace("perdus", "")
    again = _function("recommence")
    assert "_pose mj_n" not in again  # the dolls on the altar stay there
    assert "tag @a remove mj_km_prise" in again


def test_a_friend_can_open_the_hollow_tree() -> None:
    assert f"function minijeux:{GAME}/force" in _function("serrure")
    assert f"function minijeux:{GAME}/libere" in _function("force")
    assert "tag @a remove mj_km_prise" in _function("libere")


def test_no_doll_is_ever_lost() -> None:
    assert f"function minijeux:{GAME}/lache" in _function("attrape")
    count = _function("compte_poupees")
    assert f"function minijeux:{GAME}/pose_poupee" in count
    for of_whom in ("mj_km_porteur", "mj_km_perdue", "_pose mj_n"):
        assert of_whom in count


def test_the_forest_is_the_same_at_every_game() -> None:
    """Doors, hedges, ropes and lights: whatever the story changes is put back."""
    for moment in ("pret", "depart", "fin"):
        assert f"function minijeux:{GAME}/ferme" in _function(moment), moment
    closed = _function("ferme")
    changed = set[str]()
    for name, text in _all().items():
        if name in ("ferme", "eteint", "eclaire", "noir"):  # the lamps look after themselves
            continue
        changed |= set(re.findall(r"(?:^|run )setblock (-?\d+ \d+ -?\d+) ", text, re.M))
        changed |= set(re.findall(r"(?:^|run )fill ([-\d]+(?: [-\d]+){5}) ", text, re.M))
    assert len(changed) > 20
    for spot in changed:
        assert re.search(rf"(setblock|fill) {spot} ", closed), spot


def test_the_lamps_go_out_with_their_bearers() -> None:
    assert f"at @s run function minijeux:{GAME}/noir" in _function("pret")
    assert f"function minijeux:{GAME}/sans_lampe" in _function("sort")


def test_the_places_go_to_those_who_reach_the_village() -> None:
    assert "scoreboard players set @s mj_place 1" in _function("sauve")
    assert "tag @s add mj_km_classe" in _function("sauve")
    assert "tag=mj_km_classe" in _data_pack()[f"function/soiree/fin_{GAME}.mcfunction"]


def test_an_empty_forest_is_put_away() -> None:
    assert f"function minijeux:{GAME}/pret" in _data_pack()[f"function/phase/{GAME}_0.mcfunction"]
    assert "kill @e[tag=mj_km_ent]" in _function("pret")


def test_who_comes_back_finds_the_others() -> None:
    """The story is long: a player whose game stopped must be able to join again."""
    assert f"function minijeux:{GAME}/rejoint" in _function("arrive")
    assert "tp @s @a[tag=mj_km_ami,limit=1]" in _function("rejoint")


def test_a_false_message_is_only_shown_to_one_player() -> None:
    """The forest borrows the name of a friend: never for everybody, never outside this game."""
    voices = [text for name, text in _all().items() if name.startswith("voix")]
    lines = [line for text in voices for line in text.splitlines() if "tellraw" in line]
    assert lines
    assert all("tellraw @s " in line for line in lines)


@pytest.mark.parametrize("sky", ["kami_train", "kami_foret", "kami_fuite"])
def test_the_night_is_dark_whatever_the_screen(sky: str) -> None:
    held = json.loads(_data_pack()[f"worldgen/biome/{sky}.json"])["attributes"]
    assert held["minecraft:visual/fog_end_distance"] <= 28
    assert held["minecraft:visual/sky_light_factor"] <= 0.2
    assert 135 <= held["minecraft:visual/sun_angle"] <= 225


def test_what_the_game_shows_is_in_the_pack() -> None:
    files = set(zipfile.ZipFile(BytesIO(_players_pack())).namelist())
    text = "".join(_all().values())
    found = 0
    for pattern, path in (
        (r'item_model(?:"|=|:)+"minijeux:([\w/]+)"', "assets/minijeux/items/{}.json"),
        (r'camera_overlay:"minijeux:([\w/]+)"', "assets/minijeux/textures/{}.png"),
        (r'texture:"minijeux:([\w/]+)"', "assets/minijeux/textures/{}.png"),
    ):
        for name in set(re.findall(pattern, text)):
            assert path.format(name) in files, name
            found += 1
    assert found > 10


def test_one_player_is_enough() -> None:
    arena = _settings(f"ArenaSpleef/arenas/{GAME}.yml")
    assert arena["team-options"]["team-amount"] == "1+"
    assert "damage-players{option=never}" in arena["options"]
