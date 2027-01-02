"""The windows made of pieces: their title, the pack that draws it, what is left without it."""

import io
import json
import re
import subprocess
import sys
from functools import cache
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest
import yaml
from PIL import Image

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack, _players_pack, _settings, shipped

ROOT = "assets/minijeux"
ROOT_OF_ALL = Path(__file__).resolve().parents[3]
# a key, what is read without the pack, and a text that the key receives (a name, a number)
TITLE = re.compile(r"<lang_or:([^:<>]+):'([^']*)'(?::'<font:[^>]+>(.*?)</font>')?/>")
ARGUMENT = re.compile(r"%zmenu_argument_(\w+)%")
GAMES = [game.id for game in minigames_bundle().games]


@cache
def _pack() -> dict[str, bytes]:
    with ZipFile(io.BytesIO(_players_pack())) as pack:
        return {name: pack.read(name) for name in pack.namelist()}


def _json(name: str) -> Any:
    return json.loads(_pack()[name])


def _lang() -> dict[str, str]:
    return dict(_json(f"{ROOT}/lang/en_us.json"))


def _title(window: str) -> str:
    return str(_settings(f"zMenu/inventories/{window}.yml")["name"])


@cache
def _windows() -> dict[str, dict[str, Any]]:
    """Every window of the menus that is drawn."""
    found = {}
    bundle = shipped()
    for name in bundle.namelist():
        if re.search(r"/zMenu/inventories/mj_\w+\.yml$", name):
            window = yaml.safe_load(bundle.read(name))
            if window["items"]:
                found[name.rsplit("/", 1)[1].removesuffix(".yml")] = window
    return found


WINDOWS = sorted(_windows())


# ------------------------------------------------------------------ what the client draws
@cache
def _letters(font: str = "hanami") -> dict[str, tuple[str, int, int, int, int]]:
    """letter -> its picture, how far it moves the pen, how wide and high it shows, and its top."""
    out: dict[str, tuple[str, int, int, int, int]] = {}
    for provider in _json(f"{ROOT}/font/{font}.json")["providers"]:
        if provider["type"] == "space":
            out |= {char: ("", by, 0, 0, 0) for char, by in provider["advances"].items()}
            continue
        name = provider["file"].rsplit("/", 1)[1].removesuffix(".png")
        rows = provider["chars"]
        with Image.open(io.BytesIO(_pack()[f"{ROOT}/textures/font/h/{name}.png"])) as file:
            picture = file.convert("RGBA")
        w, h = picture.width // len(rows[0]), picture.height // len(rows)
        scale = provider["height"] / h
        for r, row in enumerate(rows):
            for c, char in enumerate(row):
                part = picture.crop((c * w, r * h, c * w + w, r * h + h))
                if char != "\0" and (shown := part.getchannel("A").getbbox()):
                    far = int(0.5 + shown[2] * scale) + 1
                    top = 13 - provider["ascent"]
                    out[char] = (name, far, round(w * scale), provider["height"], top)
    return out


def _drawn(window: str, args: dict[str, str]) -> list[tuple[str, int, int, int, int]]:
    """(picture, x, y, width, height) of each letter of a title, as the client lays them."""
    lang, letters, out, x = _lang(), _letters(), [], 8
    for key, _, given in TITLE.findall(_title(window)):
        text = lang.get(ARGUMENT.sub(lambda found: args.get(found[1], "?"), key), "")
        if "%1$s" in text:  # a number: its digits are all as wide; anything else ends the title
            text = text.replace("%1$s", "")
            digits = args.get(f"l{ARGUMENT.findall(given)[0]}")
            text += "\0" * int(digits or 0)
        for char in text:
            if char == "\0":
                x += 5
                continue
            name, far, wide, high, top = letters[char]
            if name:
                out.append((name, x, top, wide, high))
            x += far
    return out


@cache
def _values(window: str) -> dict[str, list[str]]:
    """argument -> the values that change what is drawn, and those that show or hide an item."""
    out: dict[str, set[str]] = {}
    for key, *_ in TITLE.findall(_title(window)):
        names = ARGUMENT.findall(key)
        if len(names) == 1:
            head, tail = key.split(f"%zmenu_argument_{names[0]}%")
            out.setdefault(names[0], set()).update(
                name[len(head) :]
                for name in _lang()
                if name.startswith(head) and name.endswith(tail)
            )
    for item in _windows()[window]["items"].values():
        for rule in item.get("view-requirement", {}).get("requirements", []):
            out.setdefault(ARGUMENT.findall(rule["placeholder"])[0], set()).add(str(rule["value"]))
    return {name: sorted(found) for name, found in out.items()}


def _shown(item: dict[str, Any], args: dict[str, str]) -> bool:
    for rule in item.get("view-requirement", {}).get("requirements", []):
        value, asked = args.get(ARGUMENT.findall(rule["placeholder"])[0], "?"), str(rule["value"])
        how = rule["action"]
        if how in ("EQUALS_STRING", "DIFFERENT_STRING"):
            good = (value == asked) == (how == "EQUALS_STRING")
        else:
            left, right = int(value), int(asked)
            good = {
                "EQUAL_TO": left == right,
                "SUPERIOR_OR_EQUAL": left >= right,
                "LOWER": left < right,
            }[how]
        if not good:
            return False
    return True


def _slots(item: dict[str, Any]) -> list[int]:
    return [int(slot) for slot in item.get("slots", [item.get("slot")])]


# one that is wider than 256 pixels of its picture is cut in pieces, from « _00 »
BOARD = re.compile(r"(?:plaque|rose)_(?:fleche_\d|(\d+)x(\d+)(?:_([a-z]+))?)(?:_00)?")


def _boards(window: str, args: dict[str, str]) -> list[set[int]]:
    """The slots that each drawn button covers, which it must cover entirely."""
    out = []
    for name, x, y, *_ in _drawn(window, args):
        if found := BOARD.fullmatch(name):
            wide, high = int(found[1] or 16), int(found[2] or 16)
            halo = 2 if found[3] == "attend" else 0
            x, y = x + halo - 8, y + halo - 18
            assert x % 18 == y % 18 == 0 and (wide + 2) % 18 == (high + 2) % 18 == 0, (window, name)
            out.append(
                {
                    9 * (y // 18 + r) + x // 18 + c
                    for r in range((high + 2) // 18)
                    for c in range((wide + 2) // 18)
                }
            )
    return out


@pytest.mark.parametrize("window", WINDOWS)
def test_what_answers_to_a_click_is_what_is_drawn(window: str) -> None:
    """Under each button, one click only and over all of it; and no click where nothing is seen."""
    values, items = _values(window), _windows()[window]["items"]
    for turn in range(max([1, *(min(4, len(found)) for found in values.values())])):
        args = {name: found[turn % len(found)] for name, found in values.items()}
        buttons = {name: item for name, item in items.items() if _shown(item, args)}
        covered: set[int] = set()
        for board in _boards(window, args):
            assert not covered & board, (window, args, "two buttons overlap")
            covered |= board
            under = [item for item in buttons.values() if set(_slots(item)) & board]
            assert set().union(*(_slots(item) for item in under)) == board, (window, board)
            clicks = {
                json.dumps([item.get("actions"), item.get("click-requirement")]) for item in under
            }
            assert len(clicks) == 1, (window, board)
        wells = {
            9 * ((y - 13) // 18) + (x - 3) // 18
            for name, x, y, *_ in _drawn(window, args)
            if name.startswith(("case_", "recompense_", "onglet_", "i_onglet_"))
        }
        for name, item in buttons.items():
            unseen = item["item"].get("material") == "GRAY_STAINED_GLASS_PANE"
            if unseen and ("actions" in item or "click-requirement" in item):
                assert set(_slots(item)) <= covered | wells, (
                    window,
                    name,
                    "nothing is drawn there",
                )


@pytest.mark.parametrize("window", WINDOWS)
def test_nothing_is_drawn_outside_of_the_window(window: str) -> None:
    values, rows = _values(window), _windows()[window]["size"] // 9
    for turn in range(max([1, *map(len, values.values())])):
        args = {name: found[turn % len(found)] for name, found in values.items()}
        for name, x, y, wide, _ in _drawn(window, args):
            assert x >= 0 and x + wide <= 176 + 8 and -9 <= y <= 114 + 18 * rows, (
                window,
                name,
                x,
                y,
            )


@pytest.mark.parametrize("window", WINDOWS)
def test_every_piece_of_a_title_is_in_the_pack(window: str) -> None:
    lang, letters = _lang(), set()
    for provider in _json(f"{ROOT}/font/hanami.json")["providers"]:
        letters |= (
            set(provider["advances"]) if "advances" in provider else set("".join(provider["chars"]))
        )
    keys = [key for key, *_ in TITLE.findall(_title(window))]
    assert len(keys) >= 3
    for key in keys:
        shape = re.compile(ARGUMENT.sub("@", key).replace(".", r"\.").replace("@", r"[a-z0-9_]+"))
        found = [name for name in lang if shape.fullmatch(name)]
        assert found, key
        for name in found:
            assert set(lang[name].replace("%1$s", "")) <= letters, name


@pytest.mark.parametrize("window", WINDOWS)
def test_without_the_pack_a_plain_title_is_read(window: str) -> None:
    """Every piece says nothing then; the last one, empty with the pack, says the name."""
    *pieces, plain = TITLE.findall(_title(window))
    assert all(said == "" for _, said, _ in pieces)
    assert plain[1] and _lang()[plain[0]] == ""
    for item in _settings(f"zMenu/inventories/{window}.yml")["items"].values():
        if not window.startswith(
            "mj_im_"
        ):  # the tasks of the impostor are drawings: nobody plays them without the pack
            assert "item-model" not in item["item"], "what the pack brings would be missing"
        assert item["item"]["name"]


def test_without_the_pack_each_button_shows_an_item() -> None:
    """Glass says nothing. The name next to the icon of a card may stay so: the icon answers too."""
    signs = {name.rsplit("/", 1)[1][:-5] for name in _pack() if "minecraft/items/" in name}
    for window in WINDOWS:
        items = _windows()[window]["items"]
        seen: dict[str, bool] = {}
        for item in items.values():
            if "actions" in item or "click-requirement" in item:
                what = item["item"]
                glass = what.get("material") == "GRAY_STAINED_GLASS_PANE"
                answer = str(item.get("actions") or item["click-requirement"])
                seen[answer] = seen.get(answer, False) or not glass
                if what.get("model-id") == 7002:  # the pack must make it vanish
                    assert what["material"].lower() in signs, (window, what["material"])
        assert all(seen.values()), (window, [answer for answer, it in seen.items() if not it])


def test_the_home_has_a_name_and_a_look_for_all_it_may_be_given() -> None:
    lang = _lang()
    for row in (1, 2, 3):
        for game in GAMES:
            assert f"h.nom{row}.{game}" in lang
        for look in range(1, 5):
            assert any(
                re.fullmatch(rf"h\.plaque\.4x1\.{row}\.[a-z0-9-]+\.{look}", key) for key in lang
            )
    words = (
        _data_pack()["function/menu/liste.mcfunction"]
        + _data_pack()["function/menu/moment.mcfunction"]
    )
    for name in set(re.findall(r'a\.tete set value "(\w+)"', words)) | {"decouvre"}:
        assert f"h.tete.{name}" in lang
    for count in set(re.findall(r'"compte":"(\d\w+)"', words)):
        assert f"h.compte.{count}" in lang
    for side in ("avant", "apres"):
        for order in set(re.findall(rf'"{side}":([1-9]\d*)', words)):
            assert f"h.{side}.{order}" in lang
            assert f"matches {order} run" in _data_pack()["function/menu/liste.mcfunction"]


def test_what_the_game_refuses_in_a_font() -> None:
    """A letter larger than 256 pixels, or wholly above its line: the whole font would be lost."""
    for provider in _json(f"{ROOT}/font/hanami.json")["providers"]:
        if provider["type"] == "space":
            continue
        path = f"{ROOT}/textures/{provider['file'].removeprefix('minijeux:')}"
        with Image.open(io.BytesIO(_pack()[path])) as picture:
            rows = provider["chars"]
            assert picture.width % len(rows[0]) == picture.height % len(rows) == 0, path
            assert picture.width // len(rows[0]) <= 256 and picture.height // len(rows) <= 256, path
        assert provider["ascent"] <= provider["height"], path
        assert len({len(row) for row in rows}) == 1, path


def _ordinary() -> dict[str, dict[str, Any]]:
    """The items of the game that our pack draws in another way for some numbers."""
    found = {
        name: _json(name)["model"] for name in _pack() if name.startswith("assets/minecraft/items/")
    }
    return {
        name: model
        for name, model in found.items()
        if model.get("property") == "minecraft:custom_model_data"
    }


def _model(model: dict[str, Any], number: int) -> Any:
    """What the client draws for a number: the last threshold that it reaches."""
    thresholds = [entry["threshold"] for entry in model["entries"]]
    assert thresholds == sorted(set(thresholds))
    reached = [entry["model"] for entry in model["entries"] if number >= entry["threshold"]]
    return reached[-1] if reached else model["fallback"]


def test_an_ordinary_item_only_changes_with_our_number() -> None:
    """The glass vanishes and the icons get smaller in our windows: nowhere else."""
    home = _settings("zMenu/inventories/mj_jeux.yml")["items"].values()
    assert all(item["item"]["model-id"] in (7001, 7002) for item in home)
    items = _ordinary()
    icons = set(
        re.findall(r"RED_BED|FEATHER|TNT|ELYTRA", _data_pack()["function/menu/donnees.mcfunction"])
    )
    assert {f"assets/minecraft/items/{icon.lower()}.json" for icon in icons} <= set(items)
    for name, model in items.items():
        assert model["fallback"], name
        for child in re.findall(r"minijeux:carte/\w+", json.dumps(model)):
            assert f"{ROOT}/models/{child.removeprefix('minijeux:')}.json" in _pack(), child


@pytest.mark.parametrize("name", sorted(_ordinary()))
def test_the_numbers_of_others_keep_the_items_of_the_game(name: str) -> None:
    """7001 and 7002 are ours. Another plugin may give any other one: its item must be seen."""
    model = _ordinary()[name]
    for number in (0, 1, 7000, 7003, 7004, 8000, 1_000_000):
        assert _model(model, number) == model["fallback"], number
    assert _model(model, 7002) == {"type": "minecraft:empty"}  # a drawn button
    if name.endswith("/gray_stained_glass_pane.json"):
        assert _model(model, 7001) == {"type": "minecraft:empty"}


def test_no_description_is_cut() -> None:
    """« Une histoire d'horreur, tous ensemble. Le dernier train... »: the end was nowhere."""
    told = {name: text for name, text in _lang().items() if name.startswith("h.")}
    assert told
    dots = {char for name, char in _dots()}
    for window in WINDOWS:
        drawn = "".join(told.get(key, "") for key, *_ in TITLE.findall(_title(window)))
        assert not any(dot * 3 in drawn for dot in dots), window


def _dots() -> set[tuple[str, str]]:
    """The full stop of each alphabet of our font: a letter of one point and nothing above."""
    found = set()
    for char, (name, _, _, _, _) in _letters().items():
        if name.startswith("texte"):
            found.add((name, char))
    return found


@pytest.mark.parametrize("game", ["bedwars", "rush", "tours", "hikabrain", "peinture"])
def test_each_team_says_how_many_chose_it(game: str) -> None:
    """Only the tooltip told it."""
    window, teams = f"mj_equipe_{game}", 4 if game == "bedwars" else 2
    for team in range(1, teams + 1):
        (key,) = [key for key, *_ in TITLE.findall(_title(window)) if f"argument_c{team}%" in key]
        shown = [_lang()[key.replace(f"%zmenu_argument_c{team}%", str(n))] for n in range(21)]
        assert all(shown) and len(set(shown)) == 21, team


def test_no_thread_runs_through_a_text() -> None:
    """« En ce moment » has a thread of gold, then its page: neither may cover the other."""
    values = _values("mj_jeux")
    assert {"jeux", "1sur2", "3sur3"} <= set(values["compte"])
    assert {"decouvre", "moment", "favoris", "recents"} <= set(values["tete"])
    for tete in values["tete"]:
        for compte in values["compte"]:
            drawn = _drawn("mj_jeux", {"tete": tete, "compte": compte})
            threads = [(x, x + wide) for name, x, _, wide, _ in drawn if name.startswith("fil_")]
            bare = _drawn("mj_jeux", {"tete": tete, "compte": "?"})
            told = [one for one in drawn if one not in bare and not one[0].startswith("fil_")]
            assert len(threads) == 1 and told, (tete, compte)
            start, end = threads[0]
            for letter, x, _, wide, _ in told:
                assert end <= x or x + wide <= start, (tete, compte, letter, x, threads)


def test_the_room_of_bedwars_counts_who_waits_as_far_as_its_picture_goes() -> None:
    lang, asks = _lang(), _data_pack()["function/salon/bedwars/fenetre.mcfunction"]
    most = int(
        re.findall(
            r"if score #w mj_n matches \d+\.\. run scoreboard players set #w mj_n (\d+)", asks
        )[0]
    )
    for count in range(most + 1):
        for row in (0, 2):
            board = rf"h\.plaque\.4x2\.{row}\.calme1-attend\d+\.{count}"
            assert any(re.fullmatch(board, key) for key in lang)
        assert count == 0 or f"h.attente0.4.{count}" in lang
    assert f"h.bas.{most}" in lang  # the players who are connected, in the home


def test_the_build_refuses_a_window_that_does_not_hold() -> None:
    """Two buttons on a square, one outside, a name too long: the build stops."""
    code = """
from rendu.cadre import Window
from rendu.pieces import Font

def refused(act):
    try:
        act()
    except AssertionError:
        return True
    return False

def window():
    return Window(Font(), "essai", "Essai")

one, tip = window(), Window.tip("white", "essai")
one.button("a", (0, 0, 3, 1), None, "Jouer", tip, None)
assert not one.font.faults
assert refused(lambda: one.button("b", (0, 2, 3, 1), None, "Voir", tip, None)), "two on a square"
assert refused(lambda: window().button("c", (5, 7, 3, 1), None, "Voir", tip, None)), "outside"
two = window()
two.button("d", (1, 0, 2, 1), None, "Un nom beaucoup trop long", tip, None)
assert two.font.faults, "a text over its board"
three = window()
three.button("retour", (5, 0, 3, 1), None, "Retour", tip, None)
assert three.items["retour"]["item"]["material"] == "ARROW", "what is seen without the pack"
"""
    subprocess.run(  # noqa: S603
        [sys.executable, "-c", code], cwd=ROOT_OF_ALL / "tools/minigames", check=True
    )
