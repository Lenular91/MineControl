"""The other maps of a minigame: each one is an arena of its own, chosen at the gate (ADR 0069)."""

import json
import math
import re
from typing import Any

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_games import EXPECTED, NUMBERED
from support.minigames_pack import _data_pack, _packed, _settings, structure

MAPS = {game: told.maps for game, told in EXPECTED.items() if told.maps > 1}
RACES = [game for game, told in EXPECTED.items() if told.race]
ARENAS = {game: [game, *(f"{game}_m{k}" for k in range(2, n + 1))] for game, n in MAPS.items()}
EVERY = [arena for arenas in ARENAS.values() for arena in arenas]
WELLS, HIDING = ARENAS["dropper"], ARENAS["hide_seek"]


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _number(arena: str) -> int:
    bundle = minigames_bundle()
    return [*(game.id for game in bundle.games), *(room for room, _ in bundle.rooms)].index(
        arena
    ) + 1


def _window(name: str) -> dict[str, Any]:
    items: dict[str, Any] = _settings(f"zMenu/inventories/mj_{name}.yml")["items"]
    return items


def _orders(button: dict[str, Any]) -> dict[str, int]:
    """What each click of a button asks for."""
    return {
        click: int(action["commands"][0].removeprefix("trigger mj_carte set "))
        for wanted in button["click-requirement"].values()
        for click in wanted["clicks"]
        for action in wanted["success"]
        if action["type"] == "player_command"
    }


def test_four_games_have_other_maps() -> None:
    more = [(room, game) for room, game in minigames_bundle().rooms if game in MAPS]
    assert sorted(more) == sorted((arena, g) for g, all_ in ARENAS.items() for arena in all_[1:])
    names = [_settings(f"BattleArena/maps/{_arena(a)}/{_map_file(a)}")["name"] for a in EVERY]
    assert len(set(names)) == len(EVERY)


def _arena(arena: str) -> str:
    name: str = _settings(f"ArenaSpleef/arenas/{arena}.yml")["name"]
    return name.lower()


def _map_file(arena: str) -> str:
    if "_m" in arena:
        return f"{arena}.yml"
    return {
        "dropper": "puits.yml",
        "jump": "ascension.yml",
        "hide_seek": "village.yml",
        "bateaux": "jardin de glace.yml",
        "elytres": "vallée.yml",
    }[arena]


@pytest.mark.parametrize("game", MAPS)
def test_each_card_leads_to_its_map(game: str) -> None:
    """Left click to play, right click to watch, whatever goes on there."""
    items, orders = _window(game), _function("carte/demande")
    for k, arena in enumerate(ARENAS[game], 1):
        cards = [button for name, button in items.items() if name.startswith(f"carte_{k}_")]
        assert len(cards) >= 3
        number = _number(arena)
        for card in cards:
            assert _orders(card)["LEFT"] == number
            assert _orders(card)["RIGHT"] == 1000 + number
        for order, what in ((number, "va"), (1000 + number, "voir")):
            assert (
                f"if score #q mj_n matches {order} run return run "
                f"function minijeux:carte/{game}/{what}_{arena}" in orders
            )
        assert f'veille/entre {{i:"{arena}"}}' in _function(f"carte/{game}/va_{arena}")
        assert f'menu:"mj_voir_{arena}"' in _function(f"carte/{game}/voir_{arena}")
        command = _settings(f"zMenu/inventories/mj_entrer_{arena}.yml")["open-requirement"]["deny"]
        assert command[0]["commands"] == [f"{_arena(arena)} join"]


@pytest.mark.parametrize("game", MAPS)
def test_the_window_gets_all_it_shows(game: str) -> None:
    """A text of the window that nobody gives would show its own name to the players."""
    shown = set(re.findall(r"%zmenu_argument_(\w+)%", json.dumps(_window(game))))
    given = set(re.findall(r"(\w+):\$\(\1\)", _function(f"carte/{game}/fenetre_ouvre")))
    told = _function(f"carte/{game}/fenetre")
    assert shown <= given
    for name in given:
        if name == "f":  # the star, the same function for every game
            assert "function minijeux:menu/aimes {" in told
            continue
        assert re.search(rf"\ba\.{name}\b|vers:\"{name}\"", told), name


def test_the_gate_and_the_compass_open_the_choice() -> None:
    gate, orders = _function("accueil/clic_interaction"), _function("carte/demande")
    for game in MAPS:
        opens = f"function minijeux:carte/{game}/fenetre"
        assert f"on target at @s run {opens}" in gate
        order = 2000 + _number(game)
        assert f"if score #q mj_n matches {order} run return run {opens}" in orders


@pytest.mark.parametrize("game", RACES)
def test_a_race_under_way_is_not_joined(game: str) -> None:
    for arena in ARENAS[game]:
        lines = _function(f"carte/{game}/va_{arena}").splitlines()
        busy = next(
            k for k, line in enumerate(lines) if f"if score #{arena}_p mj_n matches 2 run" in line
        )
        joins = next(k for k, line in enumerate(lines) if "veille/entre " in line)
        assert "run return run" in lines[busy]
        assert busy < joins


def test_each_map_has_its_own_times() -> None:
    pack = _data_pack()
    kept: dict[str, str] = {}
    for game in RACES:
        for arena in ARENAS[game]:
            (mine,) = re.findall(
                r"scoreboard players operation @s (\w+) = @s mj_temps",
                pack[f"function/{arena}/perso.mcfunction"],
            )
            kept[arena] = mine
            assert f"scoreboard objectives add {mine} dummy" in pack["function/charge.mcfunction"]
            assert f"#{arena}_record mj_n = @s mj_temps" in _function(f"{arena}/record")
    assert len(set(kept.values())) == len(kept)
    assert (kept["jump"], kept["dropper"]) == ("mj_record", "mj_record_puits")  # older times


COURSES = [race.id for race in minigames_bundle().races]


def test_each_race_is_listed_with_its_map() -> None:
    races = minigames_bundle().races
    assert set(EVERY) - set(HIDING) == set(COURSES)
    assert len({(race.game, race.map) for race in races}) == len(races)
    assert {race.game for race in races} == {"jump", "dropper", "bateaux", "elytres"}


@pytest.mark.parametrize("arena", COURSES)
def test_a_record_keeps_the_name_of_its_holder(arena: str) -> None:
    made = _function(f"{arena}/record").splitlines()
    kept = f"scoreboard players operation #{arena}_record mj_n = @s mj_temps"
    noted = f'function minijeux:records/note {{jeu:"{arena}"}}'
    assert made.index(kept) < made.index(noted)  # the time is copied from there
    told = [line for line in made if "bat le record du serveur" in line]
    assert len(told) == 1
    lobby = f"execute as @a[tag=!mj_{arena}] unless score @s mj_lieu matches 1.. run tellraw @s "
    assert told[0].startswith(lobby)  # who just came has no place yet
    assert "@a[tag=mj_champion,limit=1]" in told[0]  # a name read in a storage comes with quotes
    champion = [k for k, line in enumerate(made) if line.endswith(" mj_champion")]
    assert champion[0] < made.index(told[0]) < champion[1]

    # Those made before are found on the sign in front of the gate, once
    again = _function("records/reprend")
    sign = f"@e[type=text_display,tag=mj_record_{arena},limit=1] text.extra[0].insertion"
    assert f"matches 0.. unless data storage minijeux:records {arena}.nom run" in again
    assert sign in again


def test_a_forgotten_time_forgets_its_holder() -> None:
    forget = _function("oublie_puits") + _function("oublie_records")
    for arena in ("jump", "dropper"):
        assert f"data remove storage minijeux:records {arena}\n" in forget


def test_the_windows_tell_who_holds_each_record() -> None:
    for game in ("jump", "dropper", "bateaux", "elytres"):
        arenas = [race.id for race in minigames_bundle().races if race.game == game]
        given = _function(f"carte/{game}/fenetre")
        opened = _function(f"carte/{game}/fenetre_ouvre")
        for k, arena in enumerate(arenas, 1):
            assert f"a.p{k} set from storage minijeux:records {arena}.nom" in given
            assert f"p{k}:$(p{k})" in opened
            for state in range(3):
                lore = _window(game)[f"carte_{k}_{state}"]["item"]["lore"]
                assert any("Tenu par" in line and f"argument_p{k}%" in line for line in lore)


def _written(ticks: int) -> str:
    """The commands that write a time for a window, run here."""
    score = {"#u": ticks, "#20": 20, "#60": 60, "#5": 5, "#1200": 1200}
    held = {"y": "", "z": ""}
    for line in _function("carte/duree").splitlines():
        if step := re.fullmatch(r"scoreboard players operation (\S+) mj_n (\S+) (\S+) mj_n", line):
            to, sign, value = step[1], step[2], score[step[3]]
            before = score.get(to, 0)
            score[to] = {
                "=": value,
                "/=": before // (value or 1),
                "%=": before % (value or 1),
                "*=": before * value,
            }[sign]
        elif pad := re.fullmatch(
            r"execute if score (#\w) mj_n matches \.\.9 run data modify storage \S+ b\.(\w) "
            r'set value "0"',
            line,
        ):
            held[pad[2]] = "0" if score[pad[1]] <= 9 else ""
        elif kept := re.fullmatch(
            r"execute store result storage \S+ b\.(\w) int 1 run scoreboard players get (#\w) mj_n",
            line,
        ):
            held[kept[1]] = str(score[kept[2]])
    text = re.search(r'set value "([^"]+)"', _function("carte/duree_ecrit"))
    assert text
    return re.sub(r"\$\((\w)\)", lambda found: held[found[1]], text[1])


@pytest.mark.parametrize(
    ("ticks", "text"), [(0, "0m00.00s"), (1265, "1m03.25s"), (24199, "20m09.95s")]
)
def test_a_time_goes_in_a_window(ticks: int, text: str) -> None:
    """No space and no colon: the menu plugin would cut it there."""
    assert _written(ticks) == text


@pytest.mark.parametrize("arena", WELLS)
def test_every_dropper_has_six_wells(arena: str) -> None:
    lines = _function(f"{arena}/joueur").splitlines()
    water = [line for line in lines if "if score #eau mj_n matches 1 " in line]
    assert [line.rsplit("/", 1)[1] for line in water] == [
        *(f"suite_{number}" for number in range(1, 6)),
        "arrivee",
    ]


@pytest.mark.parametrize("arena", [arena for game in RACES for arena in ARENAS[game]])
def test_racers_start_in_front_of_their_gate(arena: str) -> None:
    """A course may leave the other way round the mountain."""
    found = re.search(r"run fill (.*) pink_stained_glass", _function(f"{arena}/depart"))
    assert found
    x1, _, z1, x2, _, z2 = map(int, found[1].split())
    gate = ((x1 + x2 + 1) / 2, (z1 + z2 + 1) / 2)
    places = _settings(f"BattleArena/maps/{_arena(arena)}/{_map_file(arena)}")["spawns"]
    spots = places["team-spawns"]["Default"]["spawns"]
    assert len({(spot["x"], spot["z"]) for spot in spots}) == 20
    if arena in WELLS:  # all around the mouth of the well
        return
    for spot in spots:
        look = math.radians(spot["yaw"])
        ahead = (gate[0] - spot["x"]) * -math.sin(look) + (gate[1] - spot["z"]) * math.cos(look)
        assert ahead > 0, spot


@pytest.mark.parametrize("arena", HIDING)
def test_each_place_to_hide_has_its_own_objects(arena: str) -> None:
    """The window and the rules number the objects each on their own side."""
    pack = _data_pack()
    (menu,) = re.findall(r'menu:"mj_(\w+)"', _function(f"{arena}/masque"))
    window = _window(menu)
    (storage,) = set(re.findall(r"set from storage (\S+) formes", _function(f"{arena}/forme_lit")))
    forms = pack["function/charge.mcfunction"].split(f"{storage} formes set value ")[1]
    objects = re.findall(r'bloc:"(\w+).*?nom:"([^"]+)"', forms.splitlines()[0])
    assert len(objects) == len(window) == 18
    for number, (block, name) in enumerate(objects, 1):
        entry = window[f"objet_{number}"]
        assert entry["item"]["material"] == block.upper()
        assert name.split(" ", 1)[1].capitalize() in entry["item"]["name"]
        assert entry["actions"][1]["commands"] == [f"trigger mj_choix set {number}"]


def test_two_places_to_hide_never_mix() -> None:
    """Two games at once: whoever hides here is not looked for over there."""
    pack = _data_pack()
    marks: dict[str, set[str]] = {}
    for arena in HIDING:
        text = "".join(t for path, t in pack.items() if path.startswith(f"function/{arena}/"))
        marks[arena] = {
            *re.findall(r"\bmj_hs\d*_(?!deja)\w+", text),
            *re.findall(r"#minijeux:\w+", text),
            *re.findall(r"storage (minijeux:\w+)", text),
            *re.findall(r"only (minijeux:\w+)", text),
            *re.findall(r'mj:"(deguise\d*|bruit\d*)"', text),
        }
        assert len(marks[arena]) > 10
        for what in ("deguise", "bruit"):
            clicks = [
                path
                for path, t in pack.items()
                if path.startswith("advancement/") and f"minijeux:{arena}/clic_{what}" in t
            ]
            assert len(clicks) == 1
    for a in HIDING:
        for b in HIDING:
            assert a == b or not marks[a] & marks[b], (a, b)


@pytest.mark.parametrize("game", MAPS)
def test_an_evening_draws_a_free_map(game: str) -> None:
    """Never the same twice in a row, and never one where others are playing."""
    count, arenas = MAPS[game], ARENAS[game]
    for picked in range(1, count + 1):
        for last in range(count + 1):
            for busy in (set(), {picked}, {picked, picked % count + 1}):
                phases = {f"#{arena}_p": 2 if k in busy else 0 for k, arena in enumerate(arenas, 1)}
                drawn = _draw(game, picked, {f"#{game}_derniere": last, **phases})
                assert 1 <= drawn <= count
                assert drawn not in busy, (picked, last, busy)
                assert busy or drawn != last
    sends = _function(f"soiree/entrer_{game}")
    assert f"function minijeux:carte/{game}/tire" in sends
    for k, arena in enumerate(arenas, 1):
        assert re.search(
            rf"if score #tire mj_n matches {k} as @a\[\S+\] at @s run "
            rf'function minijeux:veille/entre \{{i:"{arena}"\}}',
            sends,
        )
    out = _function(f"soiree/aller_{game}")  # those who wait on another map come too
    assert "execute as @a[tag=mj_libre,tag=!mj_hub] at @s run function minijeux:menu" in out
    free = _function("soiree/libres")
    assert all(f"tag @a[tag=mj_vivant_{arena}] remove mj_libre" in free for arena in arenas)


def _draw(game: str, picked: int, score: dict[str, int]) -> int:
    def holds(text: str) -> bool:
        if same := re.fullmatch(r"score (\S+) mj_n = (\S+) mj_n", text):
            return score.get(same[1]) == score.get(same[2])
        found = re.fullmatch(r"score (\S+) mj_n matches (\d+)(\.\.)?(\d+)?", text)
        assert found, text
        value, low = score.get(found[1], 0), int(found[2])
        return low <= value <= (int(found[4]) if found[4] else 10**9 if found[3] else low)

    def run(name: str) -> int:
        for line in _function(f"carte/{game}/{name}").splitlines():
            result = command(line)
            if result is not None:
                return result
        return 0

    def command(line: str) -> int | None:
        if line == f"execute store result score #tire mj_n run random value 1..{MAPS[game]}":
            score["#tire"] = picked
        elif test := re.match(r"(if|unless) (score .+?|function \S+) (?=if |unless |run )", line):
            if test[2].startswith("function"):
                fine = run(test[2].rsplit("/", 1)[1]) > 0
            else:
                fine = holds(test[2])
            if fine == (test[1] == "if"):
                return command(line[test.end() :])
        elif line.startswith("execute "):
            return command(line.removeprefix("execute "))
        elif line.startswith("run "):
            return command(line.removeprefix("run "))
        elif line.startswith("return "):
            return int(line.removeprefix("return "))
        elif line.startswith("function "):
            run(line.rsplit("/", 1)[1])
        elif step := re.fullmatch(r"scoreboard players (add|set) (\S+) mj_n (\d+)", line):
            before = score.get(step[2], 0) if step[1] == "add" else 0
            score[step[2]] = before + int(step[3])
        elif copy := re.fullmatch(r"scoreboard players operation (\S+) mj_n = (\S+) mj_n", line):
            score[copy[1]] = score[copy[2]]
        else:
            raise AssertionError(line)
        return None

    run("tire")
    assert score[f"#{game}_derniere"] == score["#tire"]
    return score["#tire"]


def test_each_new_map_has_its_sky() -> None:
    pack = _data_pack()
    laid = {
        path: set(re.findall(r"minijeux:(\w+)$", text, re.MULTILINE))
        for path, text in pack.items()
        if "/ciel_" in path
    }
    for arena in EVERY:
        if "_m" in arena:
            (sky,) = laid[f"function/pose/ciel_{arena}_0.mcfunction"]
            assert f"worldgen/biome/{sky}.json" in pack


def test_a_sky_only_changes_what_may_change_from_place_to_place() -> None:
    """The level of the daylight belongs to a whole dimension: with it in a biome, the game
    refuses the data pack and the server does not start."""
    skies = [t for path, t in _data_pack().items() if path.startswith("worldgen/biome/")]
    assert len(skies) > 15
    assert not [sky for sky in skies if "gameplay/sky_light_level" in sky]


def test_no_sun_at_the_end_of_the_corridors_of_the_school() -> None:
    """On the horizon, it was a big yellow square behind the last window."""
    school = json.loads(_data_pack()["worldgen/biome/ecole.json"])["attributes"]
    assert 135 <= school["minecraft:visual/sun_angle"] <= 225  # well under the ground
    assert abs(school["minecraft:visual/moon_angle"]) <= 45  # too high for a window


@pytest.mark.parametrize("game", MAPS)
def test_a_map_whose_game_ends_is_not_open_yet(game: str) -> None:
    """While who won is shown, nobody else enters: they are sent in once it is empty."""
    for k, arena in enumerate(ARENAS[game], 1):
        assert _draw(game, k, {f"#{game}_derniere": 0, f"#{arena}_p": 3}) != k
        lines = _function(f"carte/{game}/va_{arena}").splitlines()
        wait = next(
            n for n, line in enumerate(lines) if f"if score #{arena}_p mj_n matches 3 " in line
        )
        assert "run return run function minijeux:rejouer/file " in lines[wait]
        assert wait < next(n for n, line in enumerate(lines) if "veille/entre " in line)
        assert lines.index(f'function minijeux:rejouer/ferme {{i:"{arena}"}}') < wait + 2


@pytest.mark.parametrize("arena", ["jump", "jump_m2", "jump_m3"])
def test_a_landing_counts_from_rim_to_rim(arena: str) -> None:
    """Whoever cut across the inner edge missed the stage, then reached the summit for nothing."""
    player = _function(f"{arena}/joueur")
    for k in range(1, 7):
        back = re.search(r"tp @s (\S+) (\S+) (\S+)", _function(f"{arena}/retour_{k}"))
        zone = re.search(
            r"@s\[x=([\d.-]+),y=([\d.-]+),z=([\d.-]+),dx=([\d.]+),dy=(\d+),dz=([\d.]+)\]"
            rf" run return run function minijeux:{arena}/etape_{k}$",
            player,
            re.MULTILINE,
        )
        assert back and zone
        x, y, z, dx, dy, dz = map(float, zone.groups())
        # A player is 0.6 wide and is seen as soon as one touches the zone: feet over the rim count.
        assert (dx + 1.6, dz + 1.6) == pytest.approx((11, 11))
        assert x - 0.3 < float(back[1]) < x + dx + 1.3
        assert z - 0.3 < float(back[3]) < z + dz + 1.3
        # On the ground of the landing, sneaking (1.5 high) or not, and never from below it.
        feet = float(back[2])
        assert y < feet + 1.5 and y + dy + 1 > feet and y - 1.8 > feet - 0.5


DATA_VERSIONS = {"26.1.2": 4790}  # « world_version » in the version.json of the game


def _drawings() -> dict[str, str]:
    """The function that lays each structure."""
    return {
        name: path
        for path, text in _data_pack().items()
        for name in re.findall(r"^place template minijeux:(decor/\S+) ", text, re.MULTILINE)
    }


def test_the_drawings_are_not_kept_in_memory() -> None:
    """The game keeps every line of a function for as long as it runs: 770,000 of them, for maps
    drawn once, took more than a gigabyte."""
    sizes = {
        path: text.count("\n") for path, text in _packed().items() if path.endswith(".mcfunction")
    }
    assert sum(sizes.values()) < 100_000
    drawn = {path: size for path, size in sizes.items() if path.startswith("function/pose/")}
    assert sum(drawn.values()) < 30_000


def _corner(orders: list[str], name: str) -> tuple[int, int, int]:
    (line,) = [line for line in orders if line.startswith(f"place template minijeux:{name} ")]
    x, y, z = (int(n.lstrip("~") or 0) for n in line.split()[3:6])
    return x, y, z


def _hold(held: dict[str, Any], corner: tuple[int, int, int], boxes: list[list[int]]) -> None:
    """A lantern or a lily pad of a structure has something to lean on; those that hang from
    nothing, on purpose, are laid by a command."""
    names = [entry["Name"].removeprefix("minecraft:") for entry in held["palette"]]
    spots = {tuple(block["pos"]) for block in held["blocks"]}
    for block in held["blocks"]:
        name = names[block["state"]]
        if name not in ("lantern", "soul_lantern", "lily_pad"):
            continue
        x, y, z = block["pos"]
        above = held["palette"][block["state"]].get("Properties", {}).get("hanging") == "true"
        x, y, z = x, y + (1 if above else -1), z
        a, b, c = (n + low for n, low in zip((x, y, z), corner, strict=True))
        assert (x, y, z) in spots or any(
            x1 <= a <= x2 and y1 <= b <= y2 and z1 <= c <= z2 for x1, y1, z1, x2, y2, z2 in boxes
        ), (name, a, b, c)


def test_every_map_is_a_structure_the_game_can_read() -> None:
    drawings = _drawings()
    maps = {arena for game in (*RACES, "hide_seek") for arena in ARENAS[game]}
    assert maps | {"hub", "bedwars", "murder"} <= {name.split("/")[1] for name in drawings}
    for name, path in drawings.items():
        held = structure(name)
        assert held["DataVersion"] == DATA_VERSIONS[minigames_bundle().minecraft_version]
        steps = f"function/pose/{name.split('/')[1]}_"  # a large map takes several ticks
        assert re.fullmatch(rf"{steps}\d+\.mcfunction", path)
        # large boxes first: what hangs would fall before they are there
        orders = [
            line
            for k in range(sum(other.startswith(steps) for other in _data_pack()))
            if f"{steps}{k}.mcfunction" in _data_pack()
            for line in _data_pack()[f"{steps}{k}.mcfunction"].splitlines()
        ]
        laid = [k for k, line in enumerate(orders) if line.startswith("place ")]
        # but the water of a lake comes last, or it runs out before its bed is there
        wet = [k for k, line in enumerate(orders) if re.fullmatch(r"fill .+ (water|lava)", line)]
        assert not wet or min(wet) > max(laid), name
        rest = [
            line
            for k, line in enumerate(orders)
            if k > laid[0] and k not in wet and not line.startswith(("place ", CHECK))
        ]
        small = [
            line for line in rest if not line.endswith(" strict") and not line.startswith("clone ")
        ]
        assert all(line.startswith("setblock ") or "{" in line for line in small)
        boxes = [
            [int(n.lstrip("~") or 0) for n in line.split()[1:7]]
            for line in orders
            if line.startswith("fill ")
        ]
        _hold(held, _corner(orders, name), boxes)
        spots = {tuple(block["pos"]) for block in held["blocks"]}
        assert len(spots) == len(held["blocks"])  # nothing drawn twice
        for axis, size in enumerate(held["size"]):
            assert {min(spot[axis] for spot in spots), max(spot[axis] for spot in spots)} == {
                0,
                size - 1,
            }
        assert {block["state"] for block in held["blocks"]} == set(range(len(held["palette"])))


CHECK = "execute unless block "


def test_a_large_map_is_read_in_small_pieces() -> None:
    """The game reads a structure whole: one of 855,000 blocks filled the memory of a server of
    2 GB, and the map stayed empty."""
    for name in _drawings():
        assert len(structure(name)["blocks"]) <= 60_000, name


def test_a_piece_that_was_not_laid_is_noticed() -> None:
    """The server said that the map was built even when a piece of it was missing."""
    pack = _data_pack()
    missed = "scoreboard players set #rate mj_n 1"
    for name, path in _drawings().items():
        lines = pack[path].splitlines()
        (k,) = [
            k for k, line in enumerate(lines) if line.startswith(f"place template minijeux:{name} ")
        ]
        found = re.fullmatch(
            rf"{CHECK}(~?-?\d*) (-?\d+) (-?\d+) minecraft:(\w+) run {missed}", lines[k + 1]
        )
        assert found, (name, lines[k + 1])
        held = structure(name)
        spot = [
            int(a.lstrip("~") or 0) - low
            for a, low in zip(found.groups()[:3], _corner(lines, name), strict=True)
        ]
        (block,) = [b for b in held["blocks"] if b["pos"] == spot]
        assert held["palette"][block["state"]]["Name"] == f"minecraft:{found[4]}"
    # it is drawn again at the next start
    assert "scoreboard players set #rate mj_n 0" in pack["function/construire.mcfunction"]
    again = (
        "execute if score #rate mj_n matches 1 run execute"
        " in minecraft:overworld run schedule function minijeux:construire 40t"
    )
    assert again in pack["function/charge.mcfunction"]
    # and not at once: the server would never stop drawing
    done = pack["function/fini.mcfunction"].splitlines()
    clear = again.replace("schedule function", "schedule clear").removesuffix(" 40t")
    assert done.index("function minijeux:charge") < done.index(clear)


def test_the_game_forgets_each_drawing_once_it_is_laid() -> None:
    """It keeps every structure it has read until it stops: 360 MB, for nothing."""
    pack = _data_pack()
    held: set[str] = set()
    most = 0
    for k in range(sum(path.startswith("function/etape/") for path in pack) - 1):
        for step in re.findall(r"minijeux:(pose/\w+)", pack[f"function/etape/{k}.mcfunction"]):
            for line in pack[f"function/{step}.mcfunction"].splitlines():
                if line.startswith("place template minijeux:"):
                    held.add(line.split()[2].removeprefix("minijeux:"))
                elif line.startswith("function minijeux:oublie "):
                    held.remove(line.split('"')[1])
                # one map at a time: decor/<map>, or decor/<map>/<piece>
                assert len({name.split("/")[1] for name in held}) <= 1, step
                most = max(most, len(held))
    assert not held
    assert most <= 26  # the largest one is Neo-Edo: 80 MB
    # the corner of a structure drops it when a signal reaches it
    corner, signal, *clean = pack["function/oublie.mcfunction"].splitlines()
    spot = corner.split(" structure_block")[0]
    assert corner == f'{spot} structure_block[mode=corner]{{mode:"CORNER",name:"minijeux:$(n)"}}'
    x, y, z = spot.split()[-3:]
    assert signal.endswith(f"setblock {x} {int(y) + 1} {z} redstone_block")
    assert len(clean) == 2 and all(line.endswith(" air") for line in clean)


def test_no_order_loads_more_than_the_game_accepts() -> None:
    """Over 256 chunks it loads nothing, says nothing, and the map that grew is laid with holes."""
    areas = {
        (path, area)
        for path, text in _data_pack().items()
        for area in re.findall(r"forceload add (-?\d+ -?\d+ -?\d+ -?\d+)$", text, re.MULTILINE)
    }
    assert len(areas) > 40
    for path, area in areas:
        x, z, x2, z2 = map(int, area.split())
        many = ((x2 >> 4) - (x >> 4) + 1) * ((z2 >> 4) - (z >> 4) + 1)
        assert many <= 256, (path, area)


def test_a_vast_map_is_only_loaded_while_it_is_drawn() -> None:
    """The chunks of the elytra maps and of the boat tracks, loaded together with all the others,
    take the memory that their drawings need, then stay for nobody."""
    pack = _data_pack()
    start = pack["function/construire.mcfunction"]
    steps = [
        pack[f"function/{step}.mcfunction"]
        for k in range(sum(path.startswith("function/etape/") for path in pack) - 1)
        for step in re.findall(r"minijeux:(pose/\w+)", pack[f"function/etape/{k}.mcfunction"])
    ]
    loaded: set[str] = set()
    seen = set()
    for step in steps:
        for order, area in re.findall(r"^forceload (add|remove) (.+)$", step, re.MULTILINE):
            assert f"forceload add {area}\n" not in start
            x, z, x2, z2 = map(int, area.split())
            assert ((x2 >> 4) - (x >> 4) + 1) * ((z2 >> 4) - (z >> 4) + 1) <= 256
            (loaded.add if order == "add" else loaded.remove)(area)
        for name in re.findall(r"place template minijeux:decor/((?:elytres|bateaux)\w*)", step):
            seen.add(name)
            assert len(loaded) == (9 if "elytres" in name else 1), name  # this map, and no other
    assert seen == {*ARENAS["elytres"], *ARENAS["bateaux"]}
    assert not loaded


def test_two_drawings_never_run_at_once() -> None:
    """A server stopped while it draws starts again from the first slice: the plan it had kept is
    the same function, so that it is replaced and not doubled."""
    pack = _data_pack()
    planned = {
        name
        for text in pack.values()
        for name in re.findall(r"schedule function minijeux:((?:etape/|pose|fini)\S*)", text)
    }
    assert planned == {"pose"}
    first = pack["function/construire.mcfunction"]
    assert first.index("set #etape mj_n 0") < first.index("schedule function minijeux:pose")
    slices = [n for n in pack if re.fullmatch(r"function/etape/\d+\.mcfunction", n)]
    turn = pack["function/pose.mcfunction"]
    assert f"matches ..{len(slices)} run schedule" in turn
    assert f"matches {len(slices) + 1}.. run return run function minijeux:fini" in turn


def test_no_arena_is_lost_nor_changes_its_number() -> None:
    """The games in the order of their numbers, then their rooms, then their maps."""
    bundle = minigames_bundle()
    assert tuple(game.id for game in bundle.games) == NUMBERED
    assert set(NUMBERED) == set(EXPECTED) and len(NUMBERED) == len(EXPECTED)
    rooms = {game: sum(of == game for _, of in bundle.rooms) + 1 for game in NUMBERED}
    assert rooms == {game: told.rooms * told.maps for game, told in EXPECTED.items()}
