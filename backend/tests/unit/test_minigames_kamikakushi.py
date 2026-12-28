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
    assert scenes == list(range(1, 14))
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
    assert "matches ..2 run return" in functions["pupitre"]  # with its three fuses only
    assert 3 in {int(n) for n in re.findall(rf"{GAME}/acte_(\d+)", functions["valise_5"])}
    for k in (1, 4, 5, 6, 7, 8, 9, 10, 11, 12):
        assert k + 1 in begun[k], k
    assert f"function minijeux:{GAME}/fin" in functions["scene_13"]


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
    assert "execute as @e[tag=mj_km_ent] at @s run function minijeux:efface" in _function("pret")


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


@pytest.mark.parametrize(
    "sky", ["kami_train", "kami_route", "kami_foret", "kami_terrier", "kami_fuite"]
)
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


def test_every_sound_of_ours_is_in_the_pack() -> None:
    """A sound that is missing is only silence: nobody would say so."""
    with zipfile.ZipFile(BytesIO(_players_pack())) as archive:
        files = set(archive.namelist())
        index = json.loads(archive.read("assets/minijeux/sounds.json"))
        for sound in index.values():
            for part in sound["sounds"]:
                path = f"assets/minijeux/sounds/{part['name'].removeprefix('minijeux:')}.ogg"
                assert archive.read(path)[:4] == b"OggS", path
    pack = _data_pack()
    heard = set(re.findall(r"minijeux:(kami\.\w+)", "".join(_all().values())))
    for name, text in pack.items():
        if name.startswith("worldgen/biome/kami_"):
            heard |= set(re.findall(r"minijeux:(kami\.\w+)", text))
    assert len(heard) > 20
    assert heard <= set(index), heard - set(index)
    assert files


def test_a_face_moves_and_always_leaves() -> None:
    """Each fright shows its pictures one after the other, then nothing is left before the eyes."""
    functions = _all()
    faces = [name[5:] for name in functions if name.startswith("face_")]
    assert len(faces) >= 7
    for name in faces:
        length = int(re.findall(r"mj_km_flash (\d+)", functions[f"face_{name}"])[0])
        at = [int(t) for t in re.findall(r"_image matches (\d+) run", functions[f"image_{name}"])]
        assert at == sorted(at), name
        assert all(0 < t < length for t in at), name
        assert f"image_{name}" in functions["flash"], name
    assert re.search(r"_flash matches \.\.0 run clear @s", functions["flash"])
    assert "clear @s" in functions["choc"]


def test_the_frights_come_often_and_never_during_a_hunt() -> None:
    fright = _function("peur")
    low, high = map(int, re.findall(r"random value (\d+)\.\.(\d+)", fright)[0])
    assert low >= 30, "too often is no longer frightening"
    assert high <= 120, "not often enough"
    first = fright.index("random value 1..")
    assert "mj_km_chasseur" in fright[:first]
    kinds = set(re.findall(r"matches \d+ run return run function \S+/(\w+)", fright))
    assert len(kinds) >= 7
    for name in kinds:  # one at a time
        assert "mj_km_choc matches 0 run return 0" in _function(name), name


def test_the_three_fuses_are_one_in_each_car() -> None:
    opened = _function("ouvre_cabine")
    assert opened.count("store result score #alea") == 3
    seats = re.findall(r"positioned (\S+) (\S+) (\S+) run summon interaction", opened)
    assert len(seats) == len(set(seats)) == 9


def test_the_inspector_only_misses_who_hides() -> None:
    """Crouching, without a light, out of the aisle: the three of them."""
    look = _function("ronde_voit").splitlines()
    seen = [line for line in look if line.endswith("run scoreboard players set #vue mj_n 1")]
    assert any("mj_km_lampe matches 1" in line for line in seen)
    assert any("unless predicate minijeux:km_accroupi" in line for line in seen)
    assert any("dz=0.8" in line for line in seen)
    assert f"function minijeux:{GAME}/renvoie" in _function("choc")  # nobody is out for that
    assert "mj_km_prise" not in _function("renvoie")


def test_what_crawls_only_hears() -> None:
    noise = _function("bruit").splitlines()
    quiet = next(k for k, line in enumerate(noise) if "km_accroupi run return 0" in line)
    assert all("entendu" not in line for line in noise[:quiet])
    assert "lampe" not in _function("bruit") + _function("rampe") + _function("rampe_voit")
    run, walk = (int(n) for n in re.findall(r"distance=\.\.(\d+)", _function("bruit")))
    assert run > walk


def test_the_burrow_is_read_from_any_room_to_any_other() -> None:
    table = re.search(r"suite set value \{([^}]+)\}", _function("acte_11"))
    assert table
    after = {k: int(v) for k, v in (pair.split(":") for pair in table[1].split(","))}
    assert len(after) == 256
    for start in range(16):
        for goal in range(16):
            here, steps = start, 0
            while here != goal:
                here, steps = after[f"z{here}_{goal}"], steps + 1
                assert steps < 16, (start, goal)


def test_the_spools_and_the_dolls_grow_with_the_players() -> None:
    needed = [int(v) for v in re.findall(r"_bobines mj_n (\d+)", _function("acte_11"))]
    assert needed == sorted(needed)
    assert max(needed) < _function("acte_11").count("mj_km_place")
    dolls = [int(v) for v in re.findall(r"_but mj_n (\d+)", _function("tirage"))]
    assert dolls == sorted(dolls)
    given = _function("rend")
    assert all(f"_pose mj_n matches {k} positioned" in given for k in range(1, max(dolls) + 1))


def test_the_music_of_a_chase_stops_with_it() -> None:
    for name in ("rampe_perd", "rampe_part"):
        assert "minijeux:kami.poursuite" in _function(name), name
        assert "stopsound" in _function(name), name
    assert re.search(r"stopsound \S+ master$", _function("scene_13"), re.M)


def test_one_player_is_enough() -> None:
    arena = _settings(f"ArenaSpleef/arenas/{GAME}.yml")
    assert arena["team-options"]["team-amount"] == "1-8"
    assert "damage-players{option=never}" in arena["options"]
