"""The windows made of pieces: their title, the pack that draws it, what is left without it."""

import io
import json
import re
from functools import cache
from typing import Any
from zipfile import ZipFile

import pytest
from PIL import Image

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack, _players_pack, _settings

ROOT = "assets/minijeux"
TITLE = re.compile(r"<lang_or:([^:<>]+):'([^']*)'/>")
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


WINDOWS = ["mj_jeux", "mj_bedwars"]


@pytest.mark.parametrize("window", WINDOWS)
def test_every_piece_of_a_title_is_in_the_pack(window: str) -> None:
    lang, letters = _lang(), set()
    for provider in _json(f"{ROOT}/font/hanami.json")["providers"]:
        letters |= (
            set(provider["advances"]) if "advances" in provider else set("".join(provider["chars"]))
        )
    keys = [key for key, _ in TITLE.findall(_title(window))]
    assert len(keys) > 10
    for key in keys:
        shape = re.compile(ARGUMENT.sub("@", key).replace(".", r"\.").replace("@", r"[a-z0-9_]+"))
        found = [name for name in lang if shape.fullmatch(name)]
        assert found, key
        for name in found:
            assert set(lang[name]) <= letters, name


@pytest.mark.parametrize("window", WINDOWS)
def test_without_the_pack_a_plain_title_is_read(window: str) -> None:
    """Every piece says nothing then; the last one, empty with the pack, says the name."""
    *pieces, plain = TITLE.findall(_title(window))
    assert all(said == "" for _, said in pieces)
    assert plain[1] and _lang()[plain[0]] == ""
    for item in _settings(f"zMenu/inventories/{window}.yml")["items"].values():
        assert "item-model" not in item["item"], "what the pack brings would be missing"
        assert item["item"]["name"]


def test_the_home_has_a_name_and_a_look_for_all_it_may_be_given() -> None:
    lang = _lang()
    for row in (1, 2, 3):
        for game in GAMES:
            assert f"h.nom{row}.{game}" in lang
        for look in range(1, 5):
            assert f"h.carte{row}.{look}" in lang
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


def test_an_ordinary_item_only_changes_with_our_number() -> None:
    """The glass vanishes and the icons get smaller in our windows: nowhere else."""
    home = _settings("zMenu/inventories/mj_jeux.yml")["items"].values()
    assert all(item["item"]["model-id"] == 7001 for item in home)
    items = [name for name in _pack() if name.startswith("assets/minecraft/items/")]
    icons = set(
        re.findall(r"RED_BED|FEATHER|TNT|ELYTRA", _data_pack()["function/menu/donnees.mcfunction"])
    )
    assert {f"assets/minecraft/items/{icon.lower()}.json" for icon in icons} <= set(items)
    for name in items:
        model = _json(name)["model"]
        if model.get("property") != "minecraft:custom_model_data":
            continue
        assert [entry["threshold"] for entry in model["entries"]] == [7001]
        assert model["fallback"], name
        for child in re.findall(r"minijeux:carte/\w+", json.dumps(model)):
            assert f"{ROOT}/models/{child.removeprefix('minijeux:')}.json" in _pack(), child


def test_the_room_of_bedwars_counts_who_waits_as_far_as_its_picture_goes() -> None:
    lang, asks = _lang(), _data_pack()["function/salon/bedwars/fenetre.mcfunction"]
    most = int(
        re.findall(
            r"if score #w mj_n matches \d+\.\. run scoreboard players set #w mj_n (\d+)", asks
        )[0]
    )
    for count in range(most + 1):
        assert f"h.mode0.{count}" in lang and f"h.mode2.{count}" in lang
        assert count == 0 or f"h.attente0.{count}" in lang
    assert f"h.bas.{most}" in lang  # the players who are connected, in the home
