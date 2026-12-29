"""The impostor: tasks, one player who only pretends, and votes around the table (ADR 0093)."""

import io
import json
import re
import zipfile

import pytest
from test_minigames_create import _data_pack, _players_pack, _settings

from minecontrol.services.minigames import minigames_bundle

WINDOWS = {"recette": 4, "rouleaux": 8, "etoiles": 7, "calligraphie": 6}
TASKS = 10


def _function(name: str) -> str:
    return _data_pack()[f"function/imposteur/{name}.mcfunction"]


def _guards(name: str, before: str) -> str:
    """What a function checks before a line."""
    lines = _function(name).splitlines()
    return "\n".join(lines[: next(k for k, line in enumerate(lines) if before in line)])


def _menu(name: str) -> dict[str, dict[str, object]]:
    menu: dict[str, dict[str, object]] = _settings(f"zMenu/inventories/{name}.yml")["items"]
    return menu


def test_the_game_is_there_from_four_players() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "imposteur")
    assert (game.name, game.min_players) == ("L'imposteur", 4)
    draw = _function("tirage").splitlines()
    visit = next(k for k, line in enumerate(draw) if "imposteur/visites" in line)
    assert "matches ..3 run return run" in draw[visit]
    assert min(k for k, line in enumerate(draw) if "imposteur/designe" in line) > visit
    assert "matches 4.. run return run function minijeux:imposteur/reprise" in _function("rejoint")


def test_a_second_impostor_from_eight_players() -> None:
    lines = [line for line in _function("tirage").splitlines() if "imposteur/designe" in line]
    assert len(lines) == 2
    assert lines[1].startswith("execute if score #n mj_n matches 8.. run ")


def test_nobody_gets_the_same_task_twice() -> None:
    lines = _function("pioche").splitlines()
    assert lines[0].endswith(f"random value 1..{TASKS}")
    for k in range(1, TASKS + 1):
        assert f"matches {k} unless entity @s[tag=mj_im_t{k}] run return run" in lines[k]
        assert f"tag @s add mj_im_t{k}" in _function(f"pioche_{k}")
    assert lines[-1] == "function minijeux:imposteur/pioche"  # another draw
    assert _function("taches").count("function minijeux:imposteur/pioche\n") == 5


def test_every_task_can_be_finished() -> None:
    pack = _data_pack()
    given = "\n".join(t for name, t in pack.items() if name.startswith("function/imposteur/"))
    direct = {int(n) for n in re.findall(r"set #tache mj_n (\d+)", given)}
    opened = {int(n) for n in re.findall(r"set @s mj_im_ouvre ([1-9]\d*)", given)}
    assert len(opened) == len(WINDOWS)
    assert direct | opened == set(range(1, TASKS + 1))
    assert not direct & opened


@pytest.mark.parametrize("name", WINDOWS)
def test_each_page_has_one_right_square(name: str) -> None:
    for variant in (1, 2, 3):
        for page in range(1, WINDOWS[name] + 1):
            sent = re.findall(
                r"mj_im_choix set (\d+)", str(_menu(f"mj_im_{name}_{variant}_{page}"))
            )
            assert sent.count(str(300 + page)) == 1
            assert set(sent) <= {str(300 + page), "399"}  # the last scroll is alone
    last = [line for line in _function("case").splitlines() if "imposteur/case_fin" in line]
    assert any(f"mj_im_page matches {WINDOWS[name] + 1}.. " in line for line in last)


def test_what_the_impostor_does_is_never_counted() -> None:
    before = _guards("reussi", "mj_im_fait 1")
    assert "if entity @s[tag=mj_im_imposteur] run return run" in before
    assert "mj_im_fait" not in _function("semblant")
    assert "tag=!mj_im_imposteur" in _function("compte")


def test_only_an_impostor_still_there_strikes() -> None:
    before = _guards("frappe", "imposteur/lame")
    assert "unless entity @s[tag=mj_im_vivant,tag=mj_im_imposteur] run return 0" in before
    assert "if score @s mj_im_cd matches 1.. run return 0" in before
    assert "#imposteur_e mj_n matches 1 run return 0" in before  # never during a meeting
    assert "unless entity @s[tag=mj_im_vivant,tag=!mj_im_imposteur] run return 0" in _guards(
        "tue", "imposteur/corps"
    )


@pytest.mark.parametrize("item", ["lame_ombre", "esprit"])
def test_nobody_else_sees_what_the_impostor_holds(item: str) -> None:
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as pack:
        model = json.loads(pack.read(f"assets/minijeux/items/{item}.json"))["model"]
    assert model["property"] == "minecraft:display_context"
    assert model["fallback"] == {"type": "minecraft:empty"}
    shown = {place for case in model["cases"] for place in case["when"]}
    assert shown == {"gui", "firstperson_righthand", "firstperson_lefthand"}


def test_a_vote_needs_a_clear_majority() -> None:
    lines = _function("fin_3").splitlines()
    sent = next(k for k, line in enumerate(lines) if "imposteur/chasse" in line)
    before = [line for line in lines[:sent] if "imposteur/personne" in line]
    assert [line.split(" run ")[0] for line in before] == [
        "execute if score #max mj_n matches 0",  # nobody voted
        "execute if score #ex mj_n matches 2..",  # as many voices
        "execute if score #bl mj_n >= #max mj_n",  # blank
    ]


def test_the_dead_neither_vote_nor_ring() -> None:
    assert "unless entity @s[tag=mj_im_vivant] run return 0" in _guards("vote", "mj_im_vise = #o")
    lines = _function("trie").splitlines()
    for name in ("signale", "cloche", "rallume", "gong_1", "gong_2"):
        (line,) = (line for line in lines if line.endswith(f"imposteur/{name}"))
        assert "as @a[tag=mj_im_moi,tag=mj_im_vivant]" in line


def test_a_meeting_ends_every_sabotage() -> None:
    assert "function minijeux:imposteur/calme" in _function("reunion")
    calm = _function("calme")
    for what in ("eclaire", "#imposteur_esprit mj_n 0", "ouvre_portes"):
        assert what in calm


def test_a_door_never_closes_on_somebody() -> None:
    shut = _function("ferme_portes").splitlines()
    opened = _function("ouvre_portes").splitlines()
    assert len(shut) == len(opened) > 10
    for close, clear in zip(shut, opened, strict=True):
        box = re.search(
            r"unless entity @a\[x=(\S+?),y=(\S+?),z=(\S+?),dx=(\d+),dy=2,dz=(\d+)\]", close
        )
        assert box
        x, y, z, dx, dz = (int(v) for v in box.groups())
        filled = f"run fill {x} {y} {z} {x + dx} {y + 2} {z + dz} "
        assert filled + "cherry_planks replace air" in close
        assert filled + "air replace cherry_planks" in clear


def test_the_passages_are_for_the_impostor() -> None:
    pack = _data_pack()
    ways = [t for n, t in pack.items() if re.search(r"imposteur/passe_w\d+\.", n)]
    assert len(ways) == 10
    for way in ways:
        assert "unless entity @s[tag=mj_im_imposteur] run return run" in way.splitlines()[0]


def test_the_game_is_judged_once() -> None:
    assert _function("juge").startswith(
        "execute unless score #imposteur_p mj_n matches 2 run return 0"
    )
    assert _function("fin").count("function minijeux:phase/imposteur_3") == 1


def test_no_blow_goes_through_a_wall() -> None:
    pack = _data_pack()
    stop = set(json.loads(pack["tags/block/mur_palais.json"])["values"])
    for block in ("red_terracotta", "yellow_terracotta", "calcite", "white_stained_glass"):
        assert f"minecraft:{block}" in stop


def test_the_dummies_take_eight_blows() -> None:
    lines = _function("mannequin").splitlines()
    last = next(k for k, line in enumerate(lines) if "imposteur/dojo_fini" in line)
    assert "mj_im_coup matches 8.. " in lines[last]
    assert lines.index("scoreboard players add @s mj_im_coup 1") < last
    # a left click on them only counts if the arena lets one hit what is not a player
    options = _settings("ArenaSpleef/arenas/imposteur.yml")["phases"]["ingame"]["options"]
    assert "damage-entities{option=always}" in options
    assert "damage-players{option=always}" not in options
