"""The robots of tools/robots know every game: a new one cannot come without the way to win it."""

import importlib.util
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType, SimpleNamespace

from support.minigames_games import EXPECTED
from support.minigames_pack import _data_pack

ROBOTS = Path(__file__).parents[3] / "tools/robots"
COMMON = {"quits", "cut", "visitor", "again", "party", "rebuilt", "naps", "tricks"}


def _plan() -> dict[str, list[str]]:
    order = [sys.executable, "-X", "utf8", str(ROBOTS / "campaign.py"), "--plan"]
    said = subprocess.run(order, capture_output=True, text=True, timeout=60)  # noqa: S603
    assert said.returncode == 0, said.stderr[-800:]
    found: dict[str, list[str]] = json.loads(said.stdout)
    return found


def test_the_robots_play_every_arena() -> None:
    plan = _plan()
    arenas = {
        name.removeprefix("function/phase/").removesuffix("_0.mcfunction")
        for name in _data_pack()
        if name.startswith("function/phase/") and name.endswith("_0.mcfunction")
    }
    assert set(plan) == arenas
    for arena, acts in plan.items():
        assert "win" in acts, f"{arena}: tools/robots does not know how to win"
        assert {"rebuilt", "naps", "cut"} <= set(acts), arena
    games = [acts for acts in plan.values() if set(acts) >= COMMON]
    assert len(games) >= len(EXPECTED)


def _patience() -> ModuleType:
    spec = importlib.util.spec_from_file_location("robots_patience", ROBOTS / "patience.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _wait(numbers: Callable[[float], int], wanted: int | None) -> tuple[int, float]:
    now = [0.0]

    def pause(seconds: float) -> None:
        now[0] += seconds

    found: tuple[int, float] = _patience().settled(
        lambda: numbers(now[0]), wanted, clock=lambda: now[0], pause=pause
    )
    return found


def test_the_robots_wait_for_the_furniture_and_never_take_an_empty_room_for_an_answer() -> None:
    found, waited = _wait(lambda at: 0 if at < 3.5 else 200 if at < 4 else 423, 423)
    assert found == 423
    assert 3.9 < waited < 4.5
    assert _wait(lambda at: 0 if at < 3.5 else 423, None)[0] == 423, "the first count waits as long"
    lost, waited = _wait(lambda at: 0 if at < 3.5 else 420, 423)
    assert lost == 420, "three pieces never come back: the real number is told"
    assert waited >= 12
    assert _wait(lambda at: 423 if at < 0.5 else 400, 423)[0] == 400, "passing by it is not enough"


def test_a_second_try_hides_nothing() -> None:
    bad = SimpleNamespace(arena="spleef", scenario="win", problems=["late"])
    good = SimpleNamespace(arena="rush", scenario="win", problems=[])
    played = []

    def play(arena: str, what: str) -> SimpleNamespace:
        played.append((arena, what))
        return SimpleNamespace(arena=arena, scenario=what, problems=[])

    again = _patience().second_try([good, bad], play)
    assert played == [("spleef", "win")]
    assert again[0][0] is bad
    assert bad.problems == ["late"], "the failure stays in the report"
