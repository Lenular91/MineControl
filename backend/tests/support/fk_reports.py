"""A Fallen Kingdom game that is played to its end."""

import os
import time
from datetime import UTC, datetime, timedelta

import pytest

from minecontrol.services import fk_reports
from minecontrol.services.fallen_kingdom import FkTeam
from minecontrol.services.lifecycle import ServerStatus
from support.fallen_kingdom import Game

P = "[16:49:30 INFO]: "
ASKED = "fk team chestsRoom offset 99"  # refused either way, in two different ways
TEAMS = [
    FkTeam("Rouge", "rouge", ("Alice", "Bob"), -80, 0),
    FkTeam("Bleu", "bleu", ("Carol",), 80, 0),
]
SAVE = """\
FkPI:
  TeamManager:
    Rouge:
      Members: [Alice, Bob]
      Color: '#ff5555'
      Base: {{Nexus: {{type: chests-room, state: NORMAL}}}}
    Bleu:
      Members: [Carol]
      Color: '#5555ff'
      Base: {{Nexus: {{type: chests-room, state: {blue}}}}}
Game: {{State: {state}, Day: {day}, Time: 5411}}
PlayerManager:
  Players:
    Alice: {{Kills: {kills}, Deaths: 0}}
    Carol: {{Kills: 0, Deaths: {kills}}}
"""


@pytest.fixture(autouse=True)
def distinct_moments(game: Game) -> None:
    """Windows can give the same time twice in a row, which no game does."""
    last = datetime.now(UTC)

    def clock() -> datetime:
        nonlocal last
        last = max(datetime.now(UTC), last + timedelta(microseconds=1))
        return last

    game.tracker._clock = clock


class Plugin:
    """The plugin's answers to the console, as seen on 1.8.8 and 26.1.2."""

    def __init__(self, running: bool = True) -> None:
        self.running = running

    def __call__(self, command: str) -> str | None:
        if command == ASKED:
            return P + (
                "La partie est déjà commencée, vous ne pouvez utiliser que show ou help."
                if self.running
                else "L'espace doit être un nombre entier compris entre 1 et 10 inclus."
            )
        if command == "fk game start":
            if self.running:
                return P + "La partie est déjà commencée."
            self.running = True
        elif command == "fk game stop":  # once is enough from the console, and silent
            if not self.running:
                return P + "La partie n'a pas encore commencé."
            self.running = False
        return None


def write_save(
    game: Game,
    sid: str,
    *,
    age: float = 60,
    state: str = "STARTED",
    day: int = 3,
    kills: int = 4,
    blue: str = "NORMAL",
) -> datetime:
    """The plugin's save, written ``age`` seconds ago; returns that moment."""
    path = game.servers_dir / sid / "plugins" / "FallenKingdom" / "save.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(SAVE.format(state=state, day=day, kills=kills, blue=blue), encoding="utf-8")
    written = time.time() - age
    os.utime(path, (written, written))
    return datetime.fromtimestamp(path.stat().st_mtime, UTC)


def playing(game: Game, **save: object) -> tuple[str, Plugin]:
    """A server in the middle of a game."""
    sid = game.server()
    game.run(sid)
    write_save(game, sid, **save)  # type: ignore[arg-type]
    plugin = game.reply = Plugin()
    return sid, plugin


def ready(game: Game) -> tuple[str, Plugin]:
    """A server whose teams are set, before any game."""
    sid = game.server()
    game.run(sid)
    game.service.set_teams(sid, "Maitre", TEAMS)
    game.sent.clear()
    plugin = game.reply = Plugin(running=False)
    return sid, plugin


def die(game: Game, sid: str, message: str) -> None:
    game.tracker.line(sid, f"{P}[Fk] {message}")


def kept(game: Game, sid: str) -> list[fk_reports.KeptReport]:
    return game.service.reports(sid)[1]


def stopped(game: Game, sid: str) -> None:
    game.tracker.end(sid)
    game.statuses[sid] = ServerStatus.STOPPED


def finished(game: Game) -> tuple[str, int]:
    sid, _ = playing(game)
    game.service.game(sid, "stop")
    game.sent.clear()
    return sid, kept(game, sid)[0].id
