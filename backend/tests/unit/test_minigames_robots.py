"""The robots of tools/robots know every game: a new one cannot come without the way to win it."""

import json
import subprocess
import sys
from pathlib import Path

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
