"""The titles in the minigames' data pack (ADR 0072)."""

import io
import json
import re
import zipfile

from minecontrol.services import titles
from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack, _players_pack

BUNDLE = minigames_bundle()
ARENAS = [*(game.id for game in BUNDLE.games), *(room for room, _ in BUNDLE.rooms)]


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _teams() -> dict[str, dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    for text in _data_pack().values():
        for team, option, value in re.findall(r"^team modify (mj_\w+) (\w+) (.+)$", text, re.M):
            found.setdefault(team, {})[option] = value
    return found


def _shown(prefix: str) -> str:
    text = json.loads(prefix)
    parts = text if isinstance(text, list) else [text]
    return "".join(part if isinstance(part, str) else part["text"] for part in parts)


def test_the_titles_are_those_minecontrol_takes_off_the_console() -> None:
    teams = _teams()
    assert _shown(teams["mj_a_fondateur"]["prefix"]) == titles.FOUNDER
    assert _shown(teams["mj_b_admin"]["prefix"]) == titles.ADMIN


def test_the_founder_comes_first_in_the_player_list() -> None:
    """The game sorts the list by team; a player without a team would come before all of them."""
    assert min(_teams()) == "mj_a_fondateur"
    pose = _function("titres/pose")
    assert "team join mj_c_joueur @s" in pose
    assert sorted(["mj_c_joueur", "mj_a_fondateur", "mj_b_admin"])[0] == "mj_a_fondateur"


def test_minecontrol_gives_the_list_of_the_players() -> None:
    order = _function("titres/maj")
    assert "$data modify storage minijeux:titres joueurs set value $(joueurs)" in order
    assert "scoreboard players reset * mj_titre" in order
    assert "$scoreboard players set $(nom) mj_titre $(rang)" in _function("titres/un")


def test_a_title_never_gives_a_player_away() -> None:
    """In the games with secrets, and in those where a colour tells the team."""
    pose = _function("titres/pose")
    kept = {ARENAS[int(n) - 1] for n in re.findall(r"mj_lieu matches (\d+) run", pose)}
    assert {"tnt_run", "spleef", "jump", "dropper", "de_a_coudre"} <= kept
    for secret in (
        "hide_seek",
        "murder",
        "loup_garou",
        "build_battle",
        "bedwars",
        "hikabrain",
        "hanako",
        "kamikakushi",
    ):
        assert not any(arena.startswith(secret) for arena in kept), secret


def test_a_race_keeps_the_title_and_nobody_pushes() -> None:
    """Those games put their players in a team without collisions: so is the title's there."""
    teams, each = _teams(), _function("titres/seconde")
    assert teams["mj_course"]["collisionRule"] == "never"
    for rank, team in enumerate(("mj_a_fondateur", "mj_b_admin"), 1):
        race = teams[f"{team}_course"]
        assert race["prefix"] == teams[team]["prefix"]
        assert race["collisionRule"] == "never"
        held = f"@a[team=mj_course,scores={{mj_titre={rank}}}]"
        assert f"team join {team}_course {held}" in each
        out = next(line for line in each.splitlines() if f"@a[team={team}_course]" in line)
        inside = {ARENAS[int(n) - 1] for n in re.findall(r"mj_lieu matches (\d+)", out)}
        assert {"jump", "dropper", "de_a_coudre"} <= inside
        assert not {"spleef", "murder"} & inside


def test_the_team_of_a_game_always_wins() -> None:
    """Only a player without a team, or with one of ours, is moved."""
    joins = [line for line in _function("titres/pose").splitlines() if "team join" in line]
    assert joins
    each = _function("titres/seconde")
    assert "@a[team=]" in each
    for team in ("mj_a_fondateur", "mj_b_admin", "mj_c_joueur"):
        assert f"@a[team={team}]" in each
    assert each.count("titres/pose") == 6  # and those who come out of a race


def test_the_crown_is_a_drawing_of_the_players_pack() -> None:
    """The letter stays the same, so the console still reads it; only its font changes."""
    crown = next(part for part in json.loads(_teams()["mj_a_fondateur"]["prefix"]) if part)
    assert crown["text"] == titles.FOUNDER[0]
    assert crown["font"] == "minijeux:titre"
    assert crown["color"] == "white"  # any other would tint the drawing
    assert crown["bold"] is False  # it would be drawn twice
    with zipfile.ZipFile(io.BytesIO(_players_pack())) as pack:
        (letter,) = json.loads(pack.read("assets/minijeux/font/titre.json"))["providers"]
        assert letter["chars"] == [crown["text"]]
        assert letter["ascent"] <= letter["height"] <= 9  # a line of the player list
        assert "assets/minijeux/textures/" + letter["file"].split(":")[1] in pack.namelist()
