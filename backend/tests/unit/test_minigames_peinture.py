"""Bataille de peinture: two teams paint the same sheet of paper (ADR 0089)."""

import io
import json
import re
import zipfile
from functools import cache

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack, _players_pack, _settings, drawing

ROOMS = ("peinture", "peinture_s2", "peinture_s3")
MIDDLE = -7400
PAPER = "white_concrete"
INK = {1: "pink_concrete", 2: "light_blue_concrete"}
BRUSH, BUCKET = 1, 2


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


@cache
def _blocks() -> dict[tuple[int, int, int], str]:
    blocks: dict[tuple[int, int, int], str] = {}
    for (x1, y1, z1, x2, y2, z2), block in drawing("peinture"):
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    blocks[x + MIDDLE, y, z] = block  # the drawing serves all the rooms
    return blocks


def _boxes(text: str, block: str, over: str) -> list[tuple[int, ...]]:
    return [
        tuple(map(int, box.split()))
        for box in re.findall(rf"run fill ((?:-?\d+ ){{6}}){block} replace {over}", text)
    ]


def _inside(spot: tuple[int, int, int], boxes: list[tuple[int, ...]]) -> bool:
    return any(all(b[k] <= spot[k] <= b[k + 3] for k in range(3)) for b in boxes)


def test_the_game_is_there_and_can_be_tried_alone() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "peinture")
    assert (game.name, game.category) == ("Bataille de peinture", "PvP")
    assert game.min_players == 2


def test_what_is_painted_is_what_is_counted() -> None:
    """The whole sheet is known: a share is a share of the blocks that really are paper."""
    paper = [spot for spot, block in _blocks().items() if block == PAPER]
    assert len(paper) > 2500
    load = _function("charge")
    for room in ROOMS:
        assert f"scoreboard players set #{room}_feuille mj_n {len(paper)}" in load
    for spot in paper:  # and every one of them can be seen
        around = [
            _blocks().get((spot[0] + a, spot[1] + b, spot[2] + c), "air")
            for a, b, c in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, -1))
        ]
        assert any(b == "air" or b.startswith(("light", "barrier")) or "slab" in b for b in around)


def test_a_new_game_starts_on_a_white_sheet() -> None:
    text = _function("peinture/feuille")
    paper = [spot for spot, block in _blocks().items() if block == PAPER]
    for ink in INK.values():
        boxes = _boxes(text, PAPER, ink)
        assert all(_inside(spot, boxes) for spot in paper)
        for a, b, c, d, e, f in boxes:
            assert (d - a + 1) * (e - b + 1) * (f - c + 1) <= 32768
    assert not set(_blocks().values()) & set(INK.values())  # nothing else would turn white
    # each team starts on its own colour, as large as the other's
    pads = [_boxes(text, INK[team], PAPER) for team in (1, 2)]
    sizes = [sum(_inside(spot, boxes) for spot in paper) for boxes in pads]
    assert sizes[0] == sizes[1] > 20
    assert "function minijeux:peinture/feuille" in _function("peinture/ouverture")


def test_the_two_sides_are_the_same() -> None:
    paper = {(x - MIDDLE, y, z) for (x, y, z), block in _blocks().items() if block == PAPER}
    assert paper == {(-x, y, -z) for x, y, z in paper}


def test_a_stain_gives_to_one_what_it_takes_from_the_other() -> None:
    for room in ROOMS:
        for team, other in ((1, 2), (2, 1)):
            for size in (BRUSH, BUCKET):
                lines = _function(f"{room}/tache_{team}_{size}").splitlines()
                for k, line in enumerate(lines):
                    if "store result score #a mj_n run fill" not in line:
                        continue
                    assert lines[k + 1] == (
                        f"scoreboard players operation #{room}_pts_{team} mj_n += #a mj_n"
                    )
                    if line.endswith(f"replace {INK[other]}"):
                        assert lines[k + 2] == (
                            f"scoreboard players operation #{room}_pts_{other} mj_n -= #a mj_n"
                        )
                    else:
                        assert line.endswith(f"replace {PAPER}")


def test_ones_own_colour_helps_and_the_others_slows() -> None:
    changed = _function("peinture/sol_change")
    amounts = {
        int(k): float(v)
        for k, v in re.findall(
            r"mj_pe_sol matches (\d) run attribute @s movement_speed modifier add \S+ (\S+)",
            changed,
        )
    }
    assert amounts[1] > 0 > amounts[2]
    turn = _function("peinture/jeu")
    every = {
        kind: int(k)
        for k, kind in re.findall(
            r"%= #(\d+) mj_n\nexecute if score #a mj_n matches 0 as \S+mj_pe_sol=(\S+?)}\]", turn
        )
    }
    assert every["1"] < every["..0"]
    # out of the game, nothing of it stays
    assert "movement_speed modifier remove minijeux:encre" in _function("peinture/rend")


def test_only_the_shots_of_the_players_paint() -> None:
    new = _function("peinture/nouvelle").splitlines()
    refused = next(k for k, line in enumerate(new) if line.endswith("run return run kill @s"))
    assert "if entity @s[tag=mj_peinture,tag=mj_pv]" in new[refused - 1]
    turn = _function("peinture/jeu")
    assert "type=snowball,tag=!mj_pe_vue" in turn
    assert turn != _function("peinture_s2/jeu")  # each room looks at its own sheet


def test_time_decides_and_an_equal_sheet_is_a_draw() -> None:
    clock = _function("peinture/horloge")
    assert "scoreboard players set #m mj_n 180" in clock
    assert "function minijeux:peinture/verdict" in clock
    assert (
        _function("peinture/verdict").rstrip().endswith("function minijeux:peinture/temps_ecoule")
    )
    end = _function("peinture/temps_ecoule")
    assert "#peinture_pts_1 mj_n > #peinture_pts_2 mj_n run return run" in end
    assert "function minijeux:peinture/egalite" in end


def test_the_training_is_half_of_the_sheet() -> None:
    assert (
        "execute if score #peinture_part mj_n matches 50.. run scoreboard players set"
        " #peinture_reste mj_n 0" in _function("peinture/defi")
    )
    assert "function minijeux:peinture/feuille" in _function("peinture/cibles")


def test_a_player_can_break_nothing() -> None:
    arena = _settings("ArenaSpleef/arenas/peinture.yml")
    assert arena["team-options"]["team-amount"] == "1+"
    held = _function("peinture/dote") + _function("peinture/remplit")
    assert "can_break" not in held


def test_a_long_shot_does_not_fill_the_ears() -> None:
    """The button is held for minutes: five shots a second must not be five times four sounds."""
    for room in ROOMS:
        new = _function(f"{room}/nouvelle").splitlines()
        for line in new:  # of a shot, only the bucket is heard each time: it takes seconds to fill
            assert "playsound" not in line or f"if score #quoi mj_n matches {BUCKET}" in line
        noise = _function(f"{room}/bruit").splitlines()
        assert noise[0] == "execute if score @s mj_pe_bruit matches 1.. run return 0"
        pause = re.search(r"players set @s mj_pe_bruit (\d+)", "\n".join(noise))
        assert pause is not None and int(pause[1]) >= 10  # ticks: twice a second at most
        volumes = [float(line.split()[-2]) for line in noise if "playsound" in line]
        assert volumes and max(volumes) <= 0.3
        for team in (1, 2):
            (stain,) = (
                line
                for line in _function(f"{room}/tache_{team}_{BRUSH}").splitlines()
                if "playsound" in line
            )
            assert stain.startswith(f"execute unless score #{room}_bruit mj_n matches 1.. ")
            assert float(stain.split()[-2]) <= 0.2


def test_the_sound_of_a_snowball_is_gone_from_the_textures() -> None:
    """The game plays it by itself for every shot, and a command can only cut it too late."""
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as archive:
        sounds = json.loads(archive.read("assets/minecraft/sounds.json"))
    assert sounds["entity.snowball.throw"] == {"replace": True, "sounds": []}


def test_a_brush_fills_without_a_sound() -> None:
    """« give » plays the sound of an item picked up: up to five times a second on one's colour."""
    fill = _function("peinture/remplit").splitlines()
    given = next(k for k, line in enumerate(fill) if "run give @s" in line)
    silent = [line for line in fill[:given] if "item modify entity @s" in line]
    for slot in (*(f"hotbar.{k}" for k in range(9)), "weapon.offhand"):
        assert any(
            f"if items entity @s {slot} " in line and f"modify entity @s {slot} " in line
            for line in silent
        ), slot
