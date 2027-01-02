"""The profile of a player: games, wins, records, achievements and rewards (ADR 0079)."""

import io
import json
import math
import re
import zipfile
from typing import Any

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _changes, _data_pack, _players_pack, _settings

BUNDLE = minigames_bundle()
GAMES = [game.id for game in BUNDLE.games]
ROOMS = dict(BUNDLE.rooms)
ARENAS = [*GAMES, *ROOMS]
TOGETHER = ("hanako", "kamikakushi")  # everybody on the same side
FOUNDERS = (199, 299, 399)  # the title, the trail and the victory effect of the founder
IS_FOUNDER = "if score @s mj_titre matches 1"


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _profile(name: str) -> str:
    return _function(f"profil/{name}")


def _window(name: str) -> dict[str, Any]:
    window: dict[str, Any] = _settings(f"zMenu/inventories/mj_{name}.yml")
    return window


def _achievements() -> list[str]:
    names = re.findall(r"^profil/succes/(\w+)$", "\n".join(_names()), re.M)
    assert len(names) == 28
    return names


def _names() -> list[str]:
    return [
        path.removeprefix("function/").removesuffix(".mcfunction")
        for path in _data_pack()
        if path.startswith("function/")
    ]


def _orders(window: str) -> list[int]:
    return [
        int(command.removeprefix("trigger mj_prof set "))
        for button in _window(window)["items"].values()
        for action in (
            *button.get("actions", ()),
            *(a for c in button.get("click-requirement", {}).values() for a in c["success"]),
        )
        for command in action.get("commands", ())
        if command.startswith("trigger mj_prof set ")
    ]


@pytest.mark.parametrize("arena", ARENAS)
def test_a_game_is_counted_before_its_marks_go(arena: str) -> None:
    """Who won and how is read on the tags of the game: its « oublie » takes them off."""
    game = ROOMS.get(arena, arena)
    lines = _function(f"soiree/fin_{arena}").splitlines()
    count = next(k for k, line in enumerate(lines) if f"profil/compte_{arena}" in line)
    ranked = [k for k, line in enumerate(lines) if "mj_rang" in line]
    after = [k for k, line in enumerate(lines) if "/oublie" in line or "remove mj_vivant" in line]
    assert max(ranked) < count < min(after)
    assert f"tag=mj_vivant_{arena}" in lines[count]
    assert f"add @s mj_pa_{game} 1" in _profile(f"compte_{arena}")


@pytest.mark.parametrize("arena", ARENAS)
def test_a_win_needs_somebody_else_except_together(arena: str) -> None:
    text = _profile(f"compte_{arena}")
    lines = text.splitlines()
    assert lines[0].startswith("function minijeux:menu/recent {n:")  # what the home shows again
    assert lines[1].startswith(
        "execute unless score @s mj_rang matches 1.. run return"
    )  # cut short
    wins = [line for line in text.splitlines() if "#pr_gagne mj_n 1" in line]
    assert wins
    alone = ROOMS.get(arena, arena) in TOGETHER
    assert all((f"#{arena}_prof mj_n matches 2.." in line) != alone for line in wins)


def _openings() -> dict[str, str]:
    """Each window of the profile -> the function that opens it."""
    found = {}
    for name in _names():
        opened = re.search(r"^\$zmenu open mj_(\w+) ", _function(name), re.M)
        if opened and name.startswith("profil/"):
            assert opened[1] not in found, name
            found[opened[1]] = name.removeprefix("profil/")
    return found


def test_every_game_has_its_square_with_its_numbers() -> None:
    """Once with its family, and once more with all the others."""
    shown = {game: 0 for game in GAMES}
    for window, function in _openings().items():
        items, given = _window(window)["items"], _profile(function.removesuffix("_profil"))
        for k, game in enumerate(GAMES, 1):
            if game not in items:
                continue
            shown[game] += 1
            lore = "\n".join(items[game]["item"]["lore"])
            for key, score in (("p", "mj_pa_"), ("v", "mj_vi_")):
                assert f"%zmenu_argument_{key}{k}%" in lore
                assert f"a.{key}{k} int 1 run scoreboard players get @s {score}{game}" in given
            assert re.search(r"%zmenu_argument_r\d+%", lore), game
    assert set(shown.values()) == {2}


def test_no_window_gets_a_value_it_does_not_show_or_misses_one() -> None:
    windows = {path for path in _openings() if path.startswith("profil")}
    assert {"profil", "profil_tous", "profil_succes", "profil_recompenses"} < windows
    for window, function in _openings().items():
        given = set(re.findall(r"(\w+):\$\(\1\)", _profile(function)))
        assert given == set(re.findall(r"%zmenu_argument_(\w+)%", str(_window(window)))), window


def test_who_never_won_is_not_told_that_it_is_done() -> None:
    """A score that nobody gave yet passes no « matches »: what is shown must start from nothing."""
    seen = 0
    for name in _names():
        if re.fullmatch(r"profil/succes_\d+", name):
            lines = _function(name).splitlines()
            for k, line in enumerate(lines):
                if "run scoreboard players get #pr_s mj_n" in line:
                    first = max(
                        j for j in range(k) if lines[j].startswith("scoreboard players set")
                    )
                    assert lines[first] == "scoreboard players set #pr_s mj_n 0", name
                    seen += 1
    assert seen == 6


def test_all_the_achievements_are_seen_at_once() -> None:
    """Each on its square in its three states; a click tells more, only Shift wears a title."""
    items = _window("profil_vue")["items"]
    squares = set()
    for k, name in enumerate(_in_order(), 1):
        for state in (0, 1, 2):
            button = items[f"{name}_{state}"]
            squares.add(button["slot"])
            (rule,) = button["view-requirement"]["requirements"]
            assert (rule["placeholder"], rule["value"]) == (f"%zmenu_argument_s{k}%", str(state))
            clicks = button["click-requirement"]
            page = 901 + (k - 1) // 4
            assert f"trigger mj_prof set {page}'" in str(clicks["montrer"]["success"])
            assert any(item.startswith(f"{name}_") for item in _window(_detail(page))["items"]), (
                name
            )
            if state == 1:
                assert clicks["jouer"]["clicks"] == ["SHIFT_LEFT"]
                assert f"trigger mj_prof set {100 + k}'" in str(clicks["jouer"]["success"])
            else:
                assert "jouer" not in clicks
    assert len(squares) == 28


def _in_order() -> list[str]:
    """The achievements, by their numbers."""
    return [re.findall(r"succes/(\w+)=true", _profile(f"titre_{k}"))[0] for k in range(1, 29)]


def _detail(page: int) -> str:
    return "profil_succes" + (f"_{page - 900}" if page > 901 else "")


def test_the_filters_of_the_achievements_hide_the_others() -> None:
    every, mine, missing = (_profile(f"vue_1_{kept}") for kept in range(3))
    for kept, text in enumerate((every, mine, missing)):
        start = {0: 0, 1: 3, 2: 0}[kept]  # 3: its square stays empty
        assert all(f"s{k}:{start}" in text for k in range(1, 29))
        assert f"fi:{kept}" in text
        assert text.splitlines()[-1].startswith("function minijeux:profil/vue_1_ouvre ")
    for k in range(1, 29):
        assert f"a.s{k} set value 1" in every and f"a.s{k} set value 1" in mine
        assert f"a.s{k} set value 3" in missing and f"a.s{k} set value 1" not in missing


def test_the_profile_tells_the_title_and_the_game_played_most() -> None:
    text = _profile("ouvre")
    for k, game in enumerate(GAMES, 1):
        better = f"execute if score @s mj_pa_{game} > #pr_s mj_n run scoreboard players"
        assert f"{better} set #pr_a mj_n {k}\n" in text
        # the number first: once the score is taken, the test is no longer true
        assert text.index(f"{better} set") < text.index(f"{better} operation")
    assert "a.tt int 1 run scoreboard players get @s mj_honneur" in text
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as pack:
        lang = json.loads(pack.read("assets/minijeux/lang/en_us.json"))
    for key, numbers in (("tt", (*range(29), 99)), ("jf", range(len(GAMES) + 1))):
        assert all(lang[f"h.profil.{key}.{n}"] for n in numbers)


def test_an_achievement_is_given_once_by_our_functions_only() -> None:
    pack = _data_pack()
    for name in _achievements():
        text = _profile(f"succes/{name}")
        already = f"advancements={{minijeux:succes/{name}=true}}] run return 0"
        assert already in text.splitlines()[0]
        assert f"advancement grant @s only minijeux:succes/{name}" in text
        assert "minecraft:impossible" in pack[f"advancement/succes/{name}.json"]
        given = [
            path
            for path, other in pack.items()
            if f"function minijeux:profil/succes/{name}\n" in other + "\n"
        ]
        assert given, name


def test_only_what_is_unlocked_can_be_worn() -> None:
    """The orders come from the players: each checks the achievement behind it."""
    asked = _profile("demande")
    runs = dict(re.findall(r"#q mj_n matches (\d+) run return run function (\S+)", asked))
    for window in _openings():
        for order in _orders(window):
            assert str(order) in runs, order
    for order, run in runs.items():
        # titles, trails and effects; the others only open a page
        if 100 < int(order) < 400 and int(order) not in FOUNDERS:
            text = _function(run.removeprefix("minijeux:"))
            assert "execute unless entity @s[advancements={minijeux:succes/" in text.splitlines()[0]


def test_a_reward_never_changes_a_game() -> None:
    """Particles and sounds: nothing that moves, hurts, hides or gives."""
    for name in _names():
        if re.match(r"profil/(trainee|effet)_", name):
            for line in _function(name).splitlines():
                run = line.rsplit(" run ", 1)[-1]
                own = f"function minijeux:{name}_"  # a moment of the same effect, read here too
                assert run.startswith(("particle ", "playsound ", own)), (name, line)


def test_what_the_founder_wears_is_refused_to_everybody_else() -> None:
    asked = _profile("demande")
    for order in FOUNDERS:
        (run,) = re.findall(
            rf"#q mj_n matches {order} run return run function minijeux:(\S+)", asked
        )
        first = _function(run).splitlines()[0]
        assert first.startswith(
            "execute unless score @s mj_titre matches 1 run return run tellraw @s"
        )


def test_only_the_founder_sees_that_these_rewards_exist() -> None:
    assert not set(_orders("profil_recompenses")) & set(FOUNDERS)
    assert set(_orders("profil_parures")) == set(_orders("profil_recompenses")) | set(FOUNDERS)
    opened = [line for line in _profile("recompenses").splitlines() if "profil/parures" in line]
    assert len(opened) == 1 and opened[0].startswith(f"execute {IS_FOUNDER} run return run ")


def test_who_is_no_longer_the_founder_loses_what_only_they_wear() -> None:
    second = _profile("seconde")
    for score in ("mj_honneur", "mj_trainee", "mj_effet"):
        (line,) = (
            line for line in second.splitlines() if f"{score}=99" in line and "destitue" in line
        )
        assert "unless score @s mj_titre matches 1" in line
        assert re.search(rf"if score @s {score} matches 99 run .*{score}", _profile("destitue"))


def test_the_founder_takes_each_one_off_by_choosing_it_again() -> None:
    """The title they had before comes back; there is no other trail or effect behind."""
    title = _profile("titre_99")
    assert (
        "if score @s mj_honneur matches 99 run return run function minijeux:profil/titre_avant"
        in title
    )
    assert "scoreboard players operation @s mj_honneur = @s mj_pr_avant" in _profile("titre_avant")
    assert "scoreboard players operation @s mj_pr_avant = @s mj_honneur" in title
    for kind, score in (("trainee", "mj_trainee"), ("fete", "mj_effet")):
        text = _profile(f"choisit_{kind}_99")
        assert f"scoreboard players set @s {score} 99" in text
        assert f"scoreboard players set @s {score} 0" in text


def test_the_founders_rewards_never_change_a_game() -> None:
    """Pictures and sounds, two dragons and a crown that are only drawn: they go with the effect."""
    drawn = [name for name in _names() if re.match(r"profil/sacre_\d+$", name)]
    assert len(drawn) > 50
    for name in drawn:
        for line in _function(name).splitlines():
            run = line.rsplit(" run ", 1)[-1]
            if run.startswith(("particle ", "playsound ")):
                continue
            if run.startswith("function "):  # a picture of the wave of the dragons
                assert re.search(r"tag=mj_pr_dragon\] run function minijeux:profil/onde_\d$", line)
                continue
            assert "mj_pr_sacre" in line or "mj_pr_racine" in line, (name, line)
            assert run.startswith(("summon item_display ", "tp @s ", "rotate @s ", "kill @e[")), (
                line
            )
    gone = "kill @e[type=item_display,tag=mj_pr_sacre]"
    last = max(drawn, key=lambda n: int(n.rsplit("_", 1)[1]))
    assert gone in _function(last)
    assert gone in _profile("seconde")  # who leaves in the middle


def test_the_crown_is_brought_by_two_dragons() -> None:
    """Sculpted: every link has its model, moves with the wave, and goes with the rest."""
    first = _profile("sacre_0") + "".join(
        _profile(name.removeprefix("profil/")) for name in _names() if "profil/sacre_" in name
    )
    made = {line for line in first.splitlines() if "summon item_display" in line}
    assert len(made) == 3
    models = {m for line in made for m in re.findall(r"minijeux:monstre/(\w+)", line)}
    assert {name.rsplit("_", 1)[0] for name in models} == {"dragon_or", "dragon_rose", "couronne"}
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as pack:
        assert {f"assets/minijeux/items/monstre/{name}.json" for name in models} <= set(
            pack.namelist()
        )
    for line in made:
        tags = re.findall(r"Tags:\[([^\]]*)\]", line)
        assert all('"mj_pr_sacre"' in found for found in tags)
    dragons = [line for line in made if '"mj_pr_dragon"' in line]
    for line in dragons:
        links = re.findall(r'"mj_pr_l(\d+)"', line)
        assert len(links) == len(set(links)) > 15
        for name in (n for n in _names() if re.match(r"profil/onde_\d$", n)):
            assert re.findall(r"tag=mj_pr_l(\d+)\]", _function(name)) == links


Point = tuple[float, float, float]


def _turn_x(angle: float, at: Point) -> Point:
    c, s = math.cos(angle), math.sin(angle)
    return at[0], c * at[1] - s * at[2], s * at[1] + c * at[2]


def _moved(by: dict[str, list[float]], at: Point) -> Point:
    """What the « transformation » of an item model does to a point."""
    assert by["right_rotation"] == [0, 0, 0, 1]
    x, y, z = (q * k for q, k in zip(at, by["scale"], strict=True))
    a, b, c, w = by["left_rotation"]
    assert a * a + b * b + c * c + w * w == pytest.approx(1, abs=0.002)
    tx, ty, tz = 2 * (b * z - c * y), 2 * (c * x - a * z), 2 * (a * y - b * x)
    turned = (
        x + w * tx + b * tz - c * ty,
        y + w * ty + c * tx - a * tz,
        z + w * tz + a * ty - b * tx,
    )
    dx, dy, dz = (p + q for p, q in zip(turned, by["translation"], strict=True))
    return dx, dy, dz


def _worn(pitch: float, at: Point) -> Point:
    """Where the game (26.1) draws a point of an item worn on the head of a player who looks up or
    down: from their feet, in blocks, to their left, up and forwards."""
    x, y, z = (q - 0.5 for q in at)
    x, y, z = _turn_x(math.radians(pitch), (-0.625 * x, -0.25 - 0.625 * y, 0.625 * z))
    return 0.9375 * x, 0.9375 * (1.501 - y), -0.9375 * z


def _wings() -> dict[str, Any]:
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as archive:
        model: dict[str, Any] = json.loads(archive.read("assets/minijeux/items/ailes.json"))
    assert model["model"]["property"] == "minecraft:display_context"
    (case,) = model["model"]["cases"]
    assert case["when"] == "head"
    worn: dict[str, Any] = case["model"]
    return worn


def _entries(model: dict[str, Any], index: int) -> list[dict[str, Any]]:
    assert model["type"] == "minecraft:range_dispatch"
    assert (model["property"], model.get("index", 0)) == ("minecraft:custom_model_data", index)
    entries: list[dict[str, Any]] = model["entries"]
    assert [entry["threshold"] for entry in entries] == list(range(len(entries)))
    return [entry["model"] for entry in entries]


def test_the_founders_wings_are_worn() -> None:
    """The game draws them with their owner: whatever the speed, they cannot stay behind."""
    wings = _profile("ailes")
    assert not re.search(r"summon|\btp\b|item_display", wings)
    held = "armor.head *[custom_data~{mj_ailes:1b}]"
    lines = wings.splitlines()
    (put,) = (k for k, line in enumerate(lines) if "item replace entity @s armor.head" in line)
    assert lines[put].startswith(
        "execute unless items entity @s armor.head * run "
    )  # never a helmet
    assert 'item_model="minijeux:ailes"' in lines[put]
    assert "binding_curse" in lines[put]  # it stays there, whatever they click
    assert lines[put + 1] == f"execute unless items entity @s {held} run return 0"
    # they open little by little, beat, and stay upright when the head does not
    (shown,) = (line for line in lines if "set_custom_model_data" in line)
    asked = re.findall(r'name:"(#pr_\w+)"', shown)
    opens, pitches, beats = asked
    assert f"store result score {pitches} mj_n run data get entity @s Rotation[1]" in wings
    assert re.search(rf"players add {opens} mj_n 1\n", wings)
    assert re.search(rf"players remove {opens} mj_n 1\n", wings)
    assert beats in wings
    # nobody wears them any more, or their owner left the lobby: gone in a tick
    tick = _function("tick")
    trail, off = tick.index("profil/trainee"), tick.index("profil/replie")
    assert trail < off
    assert "tag @s add mj_pr_vole" in wings
    assert "@a[tag=mj_pr_ailes,tag=!mj_pr_vole]" in tick
    fold = _profile("replie")
    assert f"if items entity @s {held} run item replace entity @s armor.head with air" in fold
    # one that was thrown away or put in a pocket
    second = _profile("seconde")
    assert "clear @a[tag=!mj_pr_ailes] *[custom_data~{mj_ailes:1b}]" in second
    assert "kill @e[type=item_display,tag=mj_pr_aile]" in second  # those of the older version


def test_the_founders_wings_stay_on_the_back_when_the_head_moves() -> None:
    """An item worn on the head turns with it: the model turns the other way."""
    opened = _entries(_wings(), 0)
    assert len(opened) > 4
    corners: list[Point] = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)]
    for level in (opened[0], opened[-1]):
        looks = _entries(level, 1)
        step = 180 / (len(looks) - 1)
        assert step <= 6
        poses = _entries(looks[0], 2)
        assert len(poses) >= 12
        parts = {part["model"].split("ailes_")[1]: part for part in poses[0]["models"]}
        assert set(parts) == {"queue", "aile_g", "aile_d", "bout_g", "bout_d"}
        for name, part in parts.items():
            seen = []
            for k, look in enumerate(looks):
                assert _entries(look, 2) == poses
                pitch = -90 + step * k
                seen.append(
                    [
                        _worn(
                            pitch, _moved(look["transformation"], _moved(part["transformation"], c))
                        )
                        for c in corners
                    ]
                )
            for other in seen:
                for a, b in zip(other, seen[0], strict=True):
                    assert a == pytest.approx(b, abs=0.02)
            # the joint: the middle of its model, in the back, on its own side
            middle = tuple(sum(c[i] for c in seen[0][1:]) / 2 - seen[0][0][i] / 2 for i in range(3))
            assert middle[2] < -0.1
            if name.startswith("aile"):
                side = 1 if name.endswith("_g") else -1
                assert middle == pytest.approx((side * 0.11, 1.575, -0.24), abs=0.02)
                up = seen[0][2][1] - seen[0][0][1]
                assert up > 1.1  # upright, and as large as before


def test_the_founders_wings_shine_in_the_dark() -> None:
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as archive:
        names = [n for n in archive.namelist() if "/models/monstre/ailes_" in n]
        assert len(names) == 5
        for name in names:
            elements = json.loads(archive.read(name))["elements"]
            assert {element["light_emission"] for element in elements} == {15}


def test_the_founders_effect_ends_before_the_players_leave() -> None:
    (length,) = re.findall(
        r"mj_effet matches 99 run scoreboard players set @s mj_pr_fete (\d+)", _profile("fete")
    )
    assert int(length) <= 6 * 20  # the shortest end of a game


def test_the_founders_title_shines() -> None:
    """The same letters in every picture, never the same colours twice in a row."""
    frames = [
        _profile(f"eclat_{k}") for k in range(len([n for n in _names() if "profil/eclat_" in n]))
    ]
    assert len(frames) > 10
    words = {"".join(re.findall(r'"?text"?: ?"([^"]*)"', frame)) for frame in frames}
    assert words == {"Shogun de Hanami"}
    assert len(set(frames)) == len(frames)


def test_the_trails_stay_in_the_lobby() -> None:
    tick = _function("tick")
    trail = next(line for line in tick.splitlines() if "profil/trainee" in line)
    assert "unless score @s mj_lieu matches 1.." in trail


def test_no_victory_effect_in_the_horror_games() -> None:
    for arena in ARENAS:
        used = "profil/fete" in _function(f"phase/{arena}_3") + _profile(f"compte_{arena}")
        assert used == (arena not in TOGETHER), arena


def test_the_older_rounds_only_raise_the_numbers() -> None:
    text = _profile("importe")
    for game in GAMES:
        assert f"$scoreboard players set #pr_i mj_n $({game}_p)" in text
        assert f"$scoreboard players operation $(nom) mj_pa_{game} > #pr_i mj_n" in text
        assert f"$scoreboard players operation $(nom) mj_vi_{game} > #pr_i mj_n" in text


def test_the_profile_opens_from_an_item_and_a_command() -> None:
    items = _changes("plugins/Akropolis/config.yml")["custom_join_items"]["items"]
    assert items["profil"]["actions"] == ["[COMMAND] profil"]
    assert len({item["slot"] for item in items.values()}) == len(items)
    commands: dict[str, Any] = _settings("zMenu/commands/profil.yml")
    (action,) = commands["commands"]["profil"]["actions"]
    assert action["commands"] == ["execute as %player% at @s run function minijeux:profil/ouvre"]


def test_a_race_that_starts_leaves_the_others_alone() -> None:
    """Two races at once: the tag of who arrived was taken off everywhere."""
    for arena in ("jump", "dropper"):
        assert "tag @a remove mj_arrive" not in _function(f"{arena}/depart")
