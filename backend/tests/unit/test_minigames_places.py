"""The games of the minigames server with fewer places than the server: Hanako and Kamikakushi."""

import json
import re

import pytest

from support.minigames_games import EXPECTED
from support.minigames_pack import _data_pack, _settings, shipped

LIMITED = {game: told.most for game, told in EXPECTED.items() if told.most < 20}


def _function(name: str) -> str:
    return _data_pack()[f"function/{name}.mcfunction"]


def _number(game: str) -> int:
    """What the arena writes in mj_lieu for who plays there."""
    joined = str(_settings(f"ArenaSpleef/arenas/{game}.yml")["events"]["on-join"])
    [number] = re.findall(r"scoreboard players set %player% mj_lieu (\d+)", joined)
    return int(number)


@pytest.mark.parametrize(("game", "most"), LIMITED.items())
def test_the_arena_itself_never_takes_more(game: str, most: int) -> None:
    """Even for who types the command of the arena."""
    assert _settings(f"ArenaSpleef/arenas/{game}.yml")["team-options"]["team-amount"] == f"1-{most}"


def test_the_other_games_keep_every_place() -> None:
    archive = shipped()
    games = json.loads(archive.read("manifest.json"))["games"]
    assert {game["id"]: game["max_players"] for game in games} == {
        game: told.most for game, told in EXPECTED.items()
    }


def archive_names() -> list[str]:
    return shipped().namelist()


@pytest.mark.parametrize("game", LIMITED)
def test_every_way_in_counts_the_places(game: str) -> None:
    enter = f"function minijeux:places/{game}/va"
    order = f"trigger mj_carte set {_number(game)}"
    door = _settings(f"zMenu/inventories/mj_{game}.yml")
    assert order in str(door["items"]["jouer"]) and f"{game} join" not in str(door)
    windows = [name for name in archive_names() if "/mj_page_" in name or "/mj_jeux." in name]
    pages = "".join(str(_settings(name)) for name in windows)
    assert f"trigger mj_menu set {11_000_000 + _number(game)}'" in pages
    assert f"{game} join" not in pages
    assert f"matches {_number(game)} run return run {enter}\n" in _function("carte/demande")
    assert enter in _function("groupe/entre")
    assert f"function minijeux:places/{game}/partage" in _function(f"soiree/entrer_{game}")
    sent = f'veille/entre {{i:"{game}"}}'
    opened = {path for path, text in _data_pack().items() if sent in text}
    assert opened == {f"function/places/{game}/un.mcfunction"}


@pytest.mark.parametrize(("game", "most"), LIMITED.items())
def test_a_group_enters_whole_or_not_at_all(game: str, most: int) -> None:
    """At 11 of 12, the leader took the last place and the group stayed out."""
    lines = _function(f"places/{game}/va").splitlines()
    one = f"function minijeux:places/{game}/un"
    count = lines.index(f"function minijeux:places/{game}/compte")
    need = lines.index("function minijeux:groupe/combien")
    short = lines.index(
        f"execute if score #{game}_reste mj_n < #besoin mj_n run return run"
        f" function minijeux:places/{game}/serre"
    )
    enters, group = lines.index(one), lines.index("function minijeux:groupe/avec")
    assert count < need < short < enters < group
    assert "minijeux:groupe/entre" in _function("groupe/avec")
    assert f"#{game}_reste mj_n {most}" in "\n".join(lines)
    # an evening shares everybody out, whatever their group
    assert one in _function(f"places/{game}/partage_un")
    # chance counts who waits there already
    assert f"function minijeux:places/{game}/compte" in _function(f"menu/libre_{game}")
    assert f"if function minijeux:menu/libre_{game} " in _function("menu/hasard")


@pytest.mark.parametrize(("game", "most"), LIMITED.items())
def test_who_finds_it_full_watches(game: str, most: int) -> None:
    number = _number(game)
    lines = _function(f"places/{game}/un").splitlines()
    count = lines.index(f"function minijeux:places/{game}/compte")
    full = lines.index(
        f"execute if score #{game}_ici mj_n matches {most}.. run return run"
        f" function minijeux:places/{game}/complet"
    )
    taken = lines.index(f"scoreboard players set @s mj_va {number}")
    opened = next(k for k, line in enumerate(lines) if "veille/entre " in line)
    assert count < full < taken < opened
    assert "tag @s remove mj_plein" in lines[full:]
    counted = _function(f"places/{game}/compte")
    assert f"scores={{mj_lieu={number}}}" in counted  # there already
    assert f"@a[scores={{mj_va={number}}}] unless score @s mj_lieu matches {number}" in counted
    told = _function(f"places/{game}/complet")
    assert "tag @s add mj_plein" in told and f"{most} joueurs" in told
    # nobody can watch before the countdown: it is tried again
    watch = _function(f"places/{game}/voir")
    assert f"execute unless score #{game}_p mj_n matches 1..2 run return 0" in watch
    assert "function minijeux:places/seconde" in _function("seconde")


@pytest.mark.parametrize("game", LIMITED)
def test_who_only_watched_comes_first_the_next_time(game: str) -> None:
    lines = _function(f"places/{game}/partage").splitlines()
    first, then = (line for line in lines if line.startswith("execute as "))
    assert "tag=mj_plein" in first and "sort=random" in first
    assert "mj_plein" not in then and "sort=random" in then
    one = _function(f"places/{game}/partage_un").splitlines()
    assert one[0] == "tag @s remove mj_rep"  # only once each


@pytest.mark.parametrize(("game", "most"), LIMITED.items())
def test_players_read_how_many_can_play(game: str, most: int) -> None:
    for name in ("mj_page_", f"mj_{game}.yml"):
        lore = "".join(
            str(_settings(k)) for k in archive_names() if f"/zMenu/inventories/{name}" in k
        )
        assert f"<white>{EXPECTED[game].least} à {most}" in lore


@pytest.mark.parametrize("game", LIMITED)
def test_who_watches_is_not_counted_among_the_players(game: str) -> None:
    """The bar said « 11/8 joueurs » while three of them only watched."""
    line = rf"execute store result score #{game} mj_n if entity (\S+)"
    [count] = re.findall(line, _function(f"arene/{game}_sec"))
    assert count == f"@a[tag=mj_{game},scores={{mj_lieu={_number(game)}}}]"
