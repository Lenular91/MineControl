"""Per-world plans. Coordinates are stored by team slot, never by player name."""

from dataclasses import dataclass
from pathlib import Path

from minecontrol.db.models import FkGame
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.file_browser import locate
from minecontrol.services.fk_commands import DEFAULT_BASE_RADIUS
from minecontrol.services.fk_console import FkPhase, load_save
from minecontrol.services.fk_layout import base_spots
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties


@dataclass(frozen=True)
class Plan:
    world: str
    players: int
    teams: int


def world_name(directory: Path) -> str:
    if not directory.is_dir():
        return "world"
    return read_properties(locate(directory, PROPERTIES_FILE)).get("level-name") or "world"


def plans(game: FkGame) -> list[Plan]:
    return [
        Plan(world, int(str(slot["players"])), int(count))
        for world, layouts in game.map_plans.items()
        for count, slot in layouts.items()
    ]


def remember(game: FkGame, world: str) -> None:
    if len(game.teams) < 2:
        return
    key = world.casefold()
    game.layout_world = key
    bases = [
        {k: team.get(k) for k in ("x", "z", "radius", "block", "manual")} for team in game.teams
    ]
    slot = {"players": game.expected_players, "bases": bases}
    game.map_plans = {**game.map_plans, key: {**game.map_plans.get(key, {}), str(len(bases)): slot}}


def apply_plan(game: FkGame, world: str) -> None:
    game.layout_world = world.casefold()
    count = len(game.teams)
    spots = base_spots(game.border_side, count)
    layout = game.map_plans.get(world.casefold(), {}).get(str(count), {})
    saved = layout.get("bases")
    updated = []
    for i, team in enumerate(game.teams):
        x, z = spots[i]
        base = saved[i] if isinstance(saved, list) and len(saved) == count else {}
        if base.get("manual"):
            x, z = base["x"], base["z"]
        updated.append(
            {
                **team,
                "x": x,
                "z": z,
                "radius": base.get("radius") or DEFAULT_BASE_RADIUS,
                "block": base.get("block"),
                "manual": bool(base.get("manual")),
            }
        )
    game.teams = updated


def switch_world(game: FkGame, directory: Path, name: str) -> None:
    saved = load_save(directory)
    if saved and saved.phase != FkPhase.WAITING:
        raise ConflictError("fk_world_in_use", "End the saved game before switching worlds.")
    current = world_name(directory)
    if game.layout_world in (None, current.casefold()):
        remember(game, current)
    apply_plan(game, name)


def check_bases(game: FkGame) -> None:
    occupied: list[tuple[int, int, int]] = []
    for team in game.teams:
        x, z = int(str(team["x"])), int(str(team["z"]))
        radius = int(str(team.get("radius", DEFAULT_BASE_RADIUS)))
        if 2 * (max(abs(x), abs(z)) + radius) >= game.border_side:
            raise RuleViolationError("fk_border", "A base lies outside the border.")
        if any(max(abs(x - a), abs(z - b)) <= r + radius for a, b, r in occupied):
            raise RuleViolationError("fk_overlap", "Two bases overlap.")
        occupied.append((x, z, radius))
