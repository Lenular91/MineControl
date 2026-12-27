"""Titles before a name (ADR 0072): what the console prints with them is still understood."""

import pytest

from minecontrol.services import titles
from minecontrol.services.console import ConsoleHub
from minecontrol.services.fk_console import FkTracker
from minecontrol.services.fk_watch import Sample
from minecontrol.services.minigames_tracker import MinigamesTracker

SID = "a" * 32
AT = "[17:28:04 INFO]: "


@pytest.mark.parametrize(
    "shown",
    [
        "♛ FONDATEUR Ana",
        "✿ ADMIN Ana",
        "♛ MAÎTRE DU JEU Ana",
        "§6§l♛ MAÎTRE §dAna",
        "? MA?TRE DU JEU Ana",  # a console that cannot write them
    ],
)
def test_a_title_is_taken_off_a_line_of_the_console(shown: str) -> None:
    assert titles.without(f"{AT}{shown} joined the game") == f"{AT}Ana joined the game"
    assert titles.without(f"{AT}Bob was slain by {shown}") == f"{AT}Bob was slain by Ana"


@pytest.mark.parametrize(
    "line",
    [
        f"{AT}<Bob> tu es ADMIN toi ?",
        f"{AT}Bob joined the game",
        "> op Ana",
        f"{AT}[Fk] Le PvP est maintenant actif.",
    ],
)
def test_the_other_lines_are_left_alone(line: str) -> None:
    assert titles.without(line) == line


def test_the_readers_of_the_console_never_see_a_title() -> None:
    fk, games = FkTracker(), MinigamesTracker(["spleef"])
    hub = ConsoleHub(listeners=[fk, games])
    hub.begin(SID)
    hub.append(SID, f"{AT}♛ FONDATEUR Ana has 1 [mj_lieu]")
    assert games.state(SID)["spleef"].players == ["Ana"]
    hub.append(SID, f"{AT}[Fk] Bob was slain by ♛ MAÎTRE DU JEU Ana")
    assert [(fall.victim, fall.killer) for fall in fk.falls(SID)] == [("Bob", "Ana")]
    assert "♛ FONDATEUR Ana" in hub.lines(SID)[0], "the user still reads what the server printed"


def test_a_position_is_read_under_a_title() -> None:
    sample = Sample(["Ana"])
    header = "♛ MAÎTRE DU JEU Ana has the following entity data: "
    sample.feed(titles.without(f'{AT}{header}"minecraft:overworld"'))
    sample.feed(titles.without(f"{AT}{header}[1.5d, 64.0d, -3.2d]"))
    assert sample.read()["ana"].x == 1
