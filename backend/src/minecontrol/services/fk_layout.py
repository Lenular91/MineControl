"""Fallen Kingdom map layout: the world border's size for the expected players,
base spots at equal angles around the centre, the pre-generation radius that
covers the map, and the ways to split the players into teams (ADR 0042).

Pure functions: no database, no network, no files.
"""

import math
from dataclasses import dataclass

from minecontrol.services.pregen import RADII

MIN_PLAYERS = 2
MAX_PLAYERS = 40
MAX_TEAMS = 10

_SIDE_BASE = 300
_SIDE_PER_PLAYER = 100
MIN_SIDE = 500
MAX_SIDE = 2000
_SPOT_RATIO = 0.3  # bases sit on a circle of 0.3 x the border's side


@dataclass(frozen=True)
class TeamSplit:
    """A way to split the players: team sizes, largest first (« 4v3v3 »)."""

    sizes: tuple[int, ...]
    label: str
    even: bool


def border_side(players: int) -> int:
    """The world border's side, in blocks, centred on 0,0."""
    side = _SIDE_BASE + _SIDE_PER_PLAYER * players
    return max(MIN_SIDE, min(MAX_SIDE, side))


def base_spots(side: int, teams: int) -> list[tuple[int, int]]:
    """``teams`` spots (x, z) at equal angles from +x, on a circle of 0.3 x ``side``."""
    radius = _SPOT_RATIO * side
    spots: list[tuple[int, int]] = []
    for index in range(teams):
        angle = 2 * math.pi * index / teams
        # + 0.0 turns -0.0 into 0.0 before rounding
        spots.append((round(radius * math.cos(angle) + 0.0), round(radius * math.sin(angle) + 0.0)))
    return spots


def pregen_radius(side: int) -> int:
    """The smallest pre-generation radius covering half the side (the largest if none)."""
    half = side / 2
    return next((radius for radius in RADII if radius >= half), RADII[-1])


def team_splits(players: int) -> list[TeamSplit]:
    """For 2 to min(MAX_TEAMS, players) teams, sizes equal to one player, fewest teams first."""
    splits: list[TeamSplit] = []
    for teams in range(2, min(MAX_TEAMS, players) + 1):
        size, extra = divmod(players, teams)
        sizes = tuple([size + 1] * extra + [size] * (teams - extra))
        splits.append(
            TeamSplit(sizes=sizes, label="v".join(str(s) for s in sizes), even=extra == 0)
        )
    return splits
