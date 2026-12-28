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


def _spoken(name: str) -> str:
    """A function with the words of its notices, each one where it is said."""

    def said(call: re.Match[str]) -> str:
        return _function(call[1]).splitlines()[0]

    return re.sub(rf"function minijeux:{GAME}/(avis_\w+)", said, _function(name))


def test_every_function_exists() -> None:
    """A call to a missing function stops the story without a word."""
    pack = _data_pack()
    for name, text in _all().items():
        for called in re.findall(r"function minijeux:([\w/]+)(?![\w/$])", text):
            assert f"function/{called}.mcfunction" in pack, (name, called)


def test_the_story_goes_from_one_scene_to_the_next() -> None:
    """Each scene is entered from the one before, and the last one ends the game."""
    functions = _all()
    scenes = sorted(int(k[6:]) for k in functions if k.startswith("scene_"))
    assert scenes == list(range(1, 22))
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
    assert 4 not in touched
    assert "matches ..2 run return" in functions["pupitre"]  # with its three fuses only
    assert f"function minijeux:{GAME}/courant" in functions["pupitre"]
    assert f"{GAME}/acte_4" in functions["courant_revient"]  # and those where they should be
    assert 3 in {int(n) for n in re.findall(rf"{GAME}/acte_(\d+)", functions["valise_6"])}
    for k in (1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 14, 16, 17, 19):
        assert k + 1 in begun[k], k
    for k, opener in (
        (14, "photo_juste"),
        (16, "clinique_ok"),
        (19, "plaque_dite"),
        (21, "depart_train"),
    ):
        assert f"{GAME}/acte_{k}" in functions[opener], k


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
    assert f"_gok mj_n matches 1 run return run function minijeux:{GAME}/apres" in _function(
        "passage"
    )
    last = [line for line in _function("apres").splitlines() if "matches 3.." in line]
    assert last
    name = last[0].rsplit("/", 1)[1]
    assert "éteignez toutes les lampes" in _spoken(name).lower()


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
    """Dropped, or gone with who left: the stone that waits for it finds it again."""
    assert f"function minijeux:{GAME}/lache" in _function("attrape")
    assert f"function minijeux:{GAME}/cherche" in _function("compte_poupees")
    missing = _function("cherche")
    assert f"function minijeux:{GAME}/pose_poupee" in missing
    for of_whom in ("mj_km_porteur", "mj_km_perdue"):
        assert of_whom in missing
    # it stays the doll of the same person
    assert "#poupee mj_n = @s mj_km_poupee" in _function("lache")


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


def test_the_places_go_to_those_who_reach_the_end() -> None:
    assert "mj_place" not in _function("atteint")  # the first houses are not the end any more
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
    "sky",
    [
        "kami_train",
        "kami_route",
        "kami_foret",
        "kami_terrier",
        "kami_fuite",
        "kami_village",
        "kami_clinique",
        "kami_arbre",
    ],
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
    stones = {name for name in _all() if re.fullmatch(r"stele_\d+", name)}
    assert len(stones) >= max(dolls)


def test_the_music_of_a_chase_stops_with_it() -> None:
    for name in ("rampe_perd", "rampe_part"):
        assert "minijeux:kami.poursuite" in _function(name), name
        assert "stopsound" in _function(name), name
    assert re.search(r"stopsound \S+ master$", _function("acte_13"), re.M)
    assert "minijeux:kami.poursuite" in _function("acte_20")


def test_one_player_is_enough() -> None:
    arena = _settings(f"ArenaSpleef/arenas/{GAME}.yml")
    assert arena["team-options"]["team-amount"] == "1-8"
    assert "damage-players{option=never}" in arena["options"]


# ---------------------------------------------------------------------- the puzzles
def _draws(name: str, score: str) -> tuple[int, int]:
    found = re.search(rf"_{score} mj_n run random value (\d+)\.\.(\d+)", _function(name))
    assert found, score
    return int(found[1]), int(found[2])


def test_the_lock_only_asks_for_what_can_be_read() -> None:
    """Each ticket names a station of a board, and the wheels show every figure."""
    boards = set(re.findall(r"voie \$\(v(\d)\)", _function("panneaux")))
    assert boards == set("123456")
    for k in (1, 2, 3):
        assert _draws("prepare", f"voie{k}") == (1, 9)
        low, high = _draws("prepare", f"bil{k}")
        given = _spoken(f"billet_{k}")
        for station in range(low, high + 1):
            assert f"_bil{k} mj_n matches {station} run tellraw" in given
        assert f"_cad{k} mj_n matches 10.. run" in _function(f"chiffre_r{k}")
        assert f"if score #{GAME}_cad{k} mj_n = #{GAME}_code{k} mj_n" in _function("cadenas")
    bags = "".join(_function(f"valise_{k}") for k in range(1, 7))
    assert all(f"/billet_{k}" in bags for k in (1, 2, 3))


def test_the_diagram_is_an_order_that_the_panel_can_take() -> None:
    lines = _function("prepare_tableau")
    orders: dict[int, dict[int, int]] = {}
    for draw, socket, fuse in re.findall(
        r"#alea mj_n matches (\d+) run scoreboard players set #\w+_sch(\d) mj_n (\d)", lines
    ):
        orders.setdefault(int(draw), {})[int(socket)] = int(fuse)
    assert len(orders) == 24
    assert f"random value 1..{len(orders)}" in lines
    assert all(sorted(order.values()) == [0, 1, 2, 3] for order in orders.values())
    assert len({tuple(order.values()) for order in orders.values()}) == 24


def test_each_verse_is_only_heard_by_one_player() -> None:
    verses = _function("vers")
    for j in range(4):
        assert re.search(rf"matches {j + 1} run return run execute as @a\S+limit=1\]", verses)
        told = [line for line in _spoken(f"vers_{j}").splitlines() if "tellraw" in line]
        assert len(told) == 4
        assert all("tellraw @s " in line for line in told)
    # the guardians show the way in the dark only once they look where they should
    assert re.search(r"_gok mj_n matches 1 run function \S+/attend_noir", _function("scene_7"))


def test_the_bells_wait_for_an_answer_as_long_as_their_tune() -> None:
    strike = _function("cloche")
    rounds = re.findall(r"_tour mj_n matches (\d) if score \S+ mj_n matches (\d)\.\. run", strike)
    assert rounds == [("0", "3"), ("1", "4"), ("2", "5")]
    played = _function("cloches")
    for note in range(5):
        assert _draws("cloches_pose", f"not{note}") == (0, 3)
        for bell in range(4):
            assert (
                f"_not{note} mj_n matches {bell} run function minijeux:{GAME}/tinte_{bell}"
                in played
            )


def test_each_doll_has_a_stone_and_says_whose_it_is() -> None:
    seen = _function("decrit")
    for k in range(1, 9):
        assert f"mj_km_id {k}" in _function(f"stele_{k}")
        assert f"mj_km_poupee matches {k} run tellraw @s" in seen
    assert "mj_km_poupee = @s mj_km_id" in _function("stele")
    assert "rend" not in _function("mains")  # walking by gives nothing back


def test_the_two_hearts_can_be_held_by_one_or_by_two() -> None:
    held = _function("coeur")
    alone = re.search(
        r"#seul mj_n matches \.\.1 run scoreboard players set @s mj_km_attend (\d+)", held
    )
    assert alone
    assert int(alone[1]) >= 500  # half a minute to reach the other one
    rooms = re.findall(r"#alea mj_n matches (\d) positioned", _function("coeurs"))
    assert sorted(rooms) == [str(k) for k in (1, 1, 2, 2, 3, 3, 4, 4)]
    assert "tenus mj_n matches 2.." in _function("coeurs_tic")


def test_nobody_stays_for_ever_on_a_puzzle() -> None:
    """A hint, a better one, then the answer: each of the last ones opens the way, or says how."""
    helps = {name[5:] for name in _all() if re.fullmatch(r"aide_[a-z]+", name)}
    assert helps == {
        *("cadenas", "tableau", "gardiens", "cloches", "steles", "coeurs"),
        *("repas", "appels", "clinique", "lanternes", "plaques"),
    }
    called = "".join(text for name, text in _all().items() if not name.startswith("aide_"))
    for name in helps:
        assert f"function minijeux:{GAME}/aide_{name}\n" in called, name
        times = [
            int(t) for t in re.findall(r"matches (\d+) run function", _function(f"aide_{name}"))
        ]
        assert times == sorted(times)
        assert len(times) == 3
        assert 1200 <= times[0] <= times[-1] <= 9600


def test_one_runs_out_of_breath_but_never_before_who_hunts() -> None:
    breath = _function("souffle")
    first = breath.index("km_court")
    assert all(
        way in breath[:first]
        for way in ("mj_km_proie", "mj_km_piste", "_e mj_n matches 12 ", "_e mj_n matches 19 ")
    )
    assert "km_souffle -0.3" in _function("court")
    assert "modifier remove minijeux:km_souffle" in _function("vide")


def test_who_counts_goes_away_when_nobody_moves() -> None:
    """She comes to breathe in a face, then leaves; she does not stay and stare for ever."""
    late = re.search(
        r"_ht mj_n matches 90\.\. run function minijeux:kamikakushi/(\w+)",
        _function("regarde_tous"),
    )
    assert late
    assert f"scoreboard players set #{GAME}_h mj_n 5" in _function(late[1])
    assert f"function minijeux:{GAME}/eloigne" in _function("respire")


def _notices() -> dict[str, str]:
    return {k: v for k, v in _all().items() if re.fullmatch(r"montre_\d+", k)}


def test_what_matters_is_shown_in_the_middle_of_the_screen() -> None:
    """The chat runs too fast: a hint, a goal, a paper or a verse is also a notice, then a page."""
    functions = _all()
    for opener in ("acte_2", "vers_0", "billet_1", "aide_cadenas_1", "lettre_1", "cortege_cloche"):
        received = [
            r
            for told in re.findall(rf"{GAME}/(avis_\w+)", functions[opener])
            for r in re.findall(rf"{GAME}/(recoit_\d+)", functions[told])
        ]
        assert received, opener
        for name in received:
            assert f"function minijeux:{GAME}/note" in functions[name], opener
    # a danger does not wait behind the others
    [bell] = re.findall(rf"{GAME}/(avis_\w+)", functions["cortege_cloche"])
    [urgent] = re.findall(rf"{GAME}/(recoit_\d+)", functions[bell])
    assert f"{GAME}/montre_" in functions[urgent].split("/en_file")[0]


def test_a_notice_is_drawn_with_letters_of_the_pack_and_fits_the_screen() -> None:
    pack = _players_pack()
    with zipfile.ZipFile(BytesIO(pack)) as files:
        fonts = {
            f"minijeux:avis_{k}": json.loads(files.read(f"assets/minijeux/font/avis_{k}.json"))
            for k in range(1, 5)
        }
    known = {
        name: {c for p in font["providers"] for line in p.get("chars", []) for c in line}
        | set(font["providers"][0]["advances"])
        for name, font in fonts.items()
    }
    assert len(_notices()) > 40
    for name, text in _notices().items():
        assert re.search(r"title @s times \d+ \d+ \d+", text), name
        [drawn] = [line for line in text.splitlines() if line.startswith("title @s subtitle ")]
        pieces = json.loads(drawn.removeprefix("title @s subtitle "))["extra"]
        assert len({piece["font"] for piece in pieces}) <= len(fonts)
        for piece in pieces:
            assert set(piece.get("text", "0")) <= known[piece["font"]] - {"\0"}, name


def _book_lines(text: str) -> int:
    """The lines a text takes in a book of the game, whose pages are 114 pixels wide."""
    narrow = {
        ".": 2,
        ",": 2,
        ":": 2,
        "i": 2,
        "!": 2,
        "'": 2,
        "l": 3,
        "t": 4,
        " ": 4,
        "f": 5,
        "k": 5,
    }
    count = 0
    for line in text.split("\n"):
        count, used = count + 1, 0
        for word in line.split(" "):
            size = sum(narrow.get(letter, 6) for letter in word)
            if used and used + size > 114:
                count, used = count + 1, 0
            used += size + 4
    return count


def test_no_page_of_the_notebook_is_cut() -> None:
    """A page of a book shows fourteen lines: the rest of a paper would never be read."""
    longest = 0
    for name, text in _data_pack().items():
        if not name.startswith(f"function/{GAME}/recoit_") or f"{GAME}/note" not in text:
            continue
        kept = text.splitlines()[0].partition(" set value ")[2]
        for page in re.split(r'(?:page|suite):(?=\[")', kept)[1:]:
            parts, _ = json.JSONDecoder().raw_decode(page)
            words = "".join(p if isinstance(p, str) else p.get("text", "00") for p in parts)
            longest = max(longest, _book_lines(words))
    assert 8 < longest <= 14


def test_the_notebook_keeps_each_thing_once_and_follows_who_comes_late() -> None:
    written = _function("ecrit").splitlines()
    assert written[0].startswith("$execute if data storage")
    assert written[0].endswith("run return 0")
    assert "prepend" in written[-1]  # the last thing found is on the first page
    assert f"function minijeux:{GAME}/herite" in _function("rejoint")
    assert "written_book" in _function("vide")  # nobody keeps it in the lobby
    assert "written_book" in _function("chaque")  # and nobody loses it
