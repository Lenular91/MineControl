"""The drawn telephone: sentences and drawings go round the table (ADR 0092)."""

import re

import pytest

from minecontrol.services.minigames import minigames_bundle
from support.minigames_pack import _data_pack

I = "#telephone_"  # noqa: E741
MIN, MOST = 3, 8


def _function(name: str) -> str:
    return _data_pack()[f"function/telephone/{name}.mcfunction"]


def _run(lines: list[str], held: dict[str, int]) -> None:
    """Runs what a function does to the numbers, and nothing else of it."""
    for line in lines:
        words = line.split()
        if words[0] == "execute" and words[1:3] == ["if", "score"]:
            name, _, kind, value = words[3:7]
            low, _, high = value.partition("..")
            top = high if ".." in value else low
            if kind != "matches" or not int(low or -(10**9)) <= held.get(name, 0) <= int(
                top or 10**9
            ):
                continue
            words = words[words.index("run") + 1 :]
        if words[:2] != ["scoreboard", "players"]:
            continue
        kind, name = words[2:4]
        if kind == "operation":
            sign, other = words[5], words[6]
            number = held[other] if not other[1:].isdigit() else int(other[1:])
            now = held.get(name, 0)
            held[name] = {
                "=": number,
                "+=": now + number,
                "-=": now - number,
                "%=": now % number if number else 0,  # as in the game: never below 0
                "/=": now // number if number else 0,
            }[sign]
        elif kind in ("set", "add", "remove"):
            number = int(words[5])
            held[name] = {"set": 0, "add": held.get(name, 0), "remove": held.get(name, 0)}[kind] + (
                -number if kind == "remove" else number
            )


def _story(players: int, player: int, step: int) -> tuple[int, int]:
    held = {f"{I}n": players, "#p": player - 1, "#sq": step}
    _run(_function("lui").splitlines(), held)
    assert held["#p"] == player
    return held["#h"], held["#a"]


def _author(players: int, story: int, step: int) -> int:
    lines = _function("scene").splitlines()
    first = next(k for k, line in enumerate(lines) if "operation #p mj_n = " in line)
    last = next(k for k, line in enumerate(lines) if "tag @s add mj_te_auteur" in line)
    held = {f"{I}n": players, f"{I}h": story, f"{I}k": step}
    _run(
        [line for line in lines[first:last] if "if score #p mj_n matches 0" not in line],
        held,
    )
    return held["#p"] or players


def test_the_game_is_there_for_three_to_eight() -> None:
    (game,) = (game for game in minigames_bundle().games if game.id == "telephone")
    assert (game.name, game.min_players) == ("Téléphone dessiné", MIN)


@pytest.mark.parametrize("players", range(MIN, MOST + 1))
def test_each_story_goes_through_every_hand_once(players: int) -> None:
    everybody = set(range(1, players + 1))
    for step in range(1, players + 1):
        assert {_story(players, p, step)[0] for p in everybody} == everybody  # one each
    for player in everybody:
        assert {_story(players, player, step)[0] for step in range(1, players + 1)} == everybody
        assert _story(players, player, 1)[0] == player  # one starts one's own story


@pytest.mark.parametrize("players", range(MIN, MOST + 1))
def test_the_theatre_names_the_right_author(players: int) -> None:
    for player in range(1, players + 1):
        assert _author(players, player, 0) == player  # whose story it is
        for step in range(1, players + 1):
            assert _author(players, _story(players, player, step)[0], step) == player


def test_no_drawing_covers_another_one() -> None:
    pack = _data_pack()
    kept: set[tuple[str, ...]] = set()
    for story in range(1, MOST + 1):
        for number in range(1, MOST // 2 + 1):
            put = pack[f"function/telephone/copie_{story}_{number}.mcfunction"].split()
            got = pack[f"function/telephone/montre_{story}_{number}.mcfunction"].split()
            assert put[-3:] == got[1:4]  # what was put there is what comes out
            kept.add(tuple(put[-3:]))
    assert len(kept) == MOST * (MOST // 2)
    states = {
        tuple(line.split()[-3:])
        for k in range(2, MOST + 2)
        for line in pack[f"function/toile/garde_{k}.mcfunction"].splitlines()
    }
    canvases = {
        tuple(pack[f"function/toile/vide_{k}.mcfunction"].split()[1:4]) for k in range(2, MOST + 2)
    }
    assert not kept & states and not kept & canvases
    # the last step of eight players is the fourth drawing: there is a place for it
    assert _story(MOST, 1, MOST)[1] == MOST // 2


def test_a_story_never_stops_at_an_empty_page() -> None:
    """Nothing written: an idea at first, then the sentence that was there before."""
    first, second = _function("range_deux").splitlines()
    assert "from storage minijeux:telephone h.h$(h).t$(d)" in first
    assert "from storage minijeux:telephone mot.p$(p)" in second
    held = {"#sq": 3}
    _run(_function("range_un").splitlines()[:1], held)
    assert held["#sq"] == 1  # the sentence before the drawing
    load = "\n".join(t for t in _data_pack().values() if "telephone idees set value" in t)
    (ideas,) = re.findall(r"telephone idees set value \[(.*)\]", load)
    assert ideas.count('","') + 1 >= MOST * 3


def test_a_sentence_is_only_shown_as_text() -> None:
    """What a player wrote is copied from storage to storage, never into a command."""
    for name, text in _data_pack().items():
        if name.startswith("function/telephone/"):
            for line in text.splitlines():
                keys = set(re.findall(r"\$\((\w+)\)", line))
                assert keys <= {*"phsaid", *"xyzXYZ", "max"}, (name, line)
    assert "string storage minijeux:telephone lu 0 90" in _function("garde")


def test_nobody_gives_a_heart_to_oneself_or_twice() -> None:
    lines = _function("aime").splitlines()
    given = next(k for k, line in enumerate(lines) if "mj_te_pts 1" in line)
    before = "\n".join(lines[:given])
    assert "if score @s mj_te_pret matches 1 run return run" in before
    assert "if entity @s[tag=mj_te_auteur] run return run" in before
    assert "scoreboard players set @a[tag=mj_te_joue] mj_te_pret 0" in _function("scene")
