"""« Maître du jeu » before the name of a Fallen Kingdom's game master (ADR 0072).

It is the prefix of a team of the game, next to those of the plugin. The master only joins it
while in no other team: in a game, a player keeps the colour of their own.

Before Minecraft 1.13 no command writes a prefix, and « color » replaces it. The team is then
added to the world's file before the server starts.
"""

import gzip
import json
import logging
import re
import zlib
from pathlib import Path

from minecontrol.services import fk_commands as fk
from minecontrol.services import nbt, titles
from minecontrol.services.fk_console import save_text
from minecontrol.services.fk_maps import world_name

logger = logging.getLogger(__name__)

TEAM = "mc_maitre"
_MAX_BYTES = 8 * 2**20
# What the plugin says of itself once it uses the teams of the game. Until then, it would
# rather make its own board if there is a team already, and the players would see two worlds.
_SHARED = re.compile(r"^\s+use-main-scoreboard: true\s*$", re.MULTILINE)


def legacy(version: str) -> bool:
    return fk.version_numbers(version) < (1, 13)


def _team(version: str) -> str:
    return "minecraft:scoreboard teams" if legacy(version) else "minecraft:team"


def join(version: str, player: str) -> str:
    """Only while they are in no team."""
    return f"{_team(version)} join {TEAM} @a[name={fk.valid_player(player)},team=]"


def give(version: str, player: str | None) -> list[str]:
    """To this one, and nobody else."""
    commands = [f"{_team(version)} empty {TEAM}"]
    return [*commands, join(version, player)] if player else commands


def set_up(version: str) -> list[str]:
    if legacy(version):
        return []  # written in the world
    prefix = {"text": titles.MASTER, "color": "#ffd166", "bold": True}
    return [
        f"minecraft:team add {TEAM}",
        f"minecraft:team modify {TEAM} prefix " + json.dumps(prefix),
        f"minecraft:team modify {TEAM} color light_purple",
    ]


def with_team(data: bytes) -> bytes:
    """The world's scores and teams, with ours; the same bytes if it is there."""
    fields = nbt.read(data)
    board = fields.setdefault("data", {})
    teams = board.setdefault("Teams", []) if isinstance(board, dict) else None
    if not isinstance(teams, list) or not all(isinstance(team, dict) for team in teams):
        raise ValueError("Not the NBT of a scoreboard.")
    if any(team.get("Name") == TEAM for team in teams):
        return data
    teams.append(
        {
            "Name": TEAM,
            "DisplayName": TEAM,
            "Prefix": titles.MASTER_LEGACY,
            "Suffix": "§r",
            "AllowFriendlyFire": nbt.Byte(1),
            "SeeFriendlyInvisibles": nbt.Byte(0),
            "NameTagVisibility": "always",
            "DeathMessageVisibility": "always",
            "Players": [],
        }
    )
    return nbt.root(fields)


def write_team(directory: Path) -> None:
    """On a stopped server of an old version. Without it the game is the same, but for the title."""
    try:
        saved = save_text(directory)
        if saved is None or _SHARED.search(saved[0]) is None:
            return
        path = directory / world_name(directory) / "data" / "scoreboard.dat"
        if path.stat().st_size > _MAX_BYTES:
            return
        with gzip.open(path) as file:
            data = file.read(_MAX_BYTES + 1)
        if len(data) > _MAX_BYTES:
            return
        changed = with_team(data)
        if changed != data:
            draft = path.with_name("scoreboard.dat.minecontrol")
            draft.write_bytes(gzip.compress(changed))
            draft.replace(path)
    except (OSError, EOFError, ValueError, zlib.error) as exc:
        logger.warning("No title written in %s: %s", directory.name, exc)
