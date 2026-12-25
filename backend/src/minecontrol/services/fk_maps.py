"""Per-world plans. Coordinates are stored by team slot, never by player name."""

from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from minecontrol.db.models import FkGame
from minecontrol.services import fk_hanami
from minecontrol.services.errors import ConflictError, RuleViolationError
from minecontrol.services.file_browser import locate
from minecontrol.services.fk_commands import DEFAULT_BASE_RADIUS, DEFAULT_TEAMS
from minecontrol.services.fk_console import FkPhase, load_save
from minecontrol.services.fk_layout import base_spots
from minecontrol.services.server_properties import PROPERTIES_FILE, read_properties

# Official page links stay in the interface. Never accept a URL from a map archive.
MAP_CAPACITY = {
    fk_hanami.KEY: fk_hanami.CAPACITY,
    "oldschool": 2,
    "flying": 2,
    "fk8": 3,
    "angel": 4,
    "gfight": 5,
    "fk10": 10,
}


class Arena(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    x: int = Field(ge=-29_990_000, le=29_990_000)
    z: int = Field(ge=-29_990_000, le=29_990_000)
    side: int = Field(ge=100, le=10000)
    capacity: int = Field(ge=2, le=10)


def arena(game: FkGame) -> Arena | None:
    data = game.arenas.get(game.layout_world or "world")
    return Arena.model_validate(data) if data else None


def requested(game: FkGame) -> str:
    return str(game.arenas.get("", {}).get("request", ""))


def shape(game: FkGame) -> Arena:
    return arena(game) or Arena(x=0, z=0, side=game.border_side, capacity=10)


def spots_for(game: FkGame, count: int) -> list[tuple[int, int]]:
    area = shape(game)
    return [(x + area.x, z + area.z) for x, z in base_spots(area.side, count)]


def check_capacity(game: FkGame, count: int) -> None:
    if count > shape(game).capacity:
        raise ConflictError("fk_capacity", "Too many teams for this map.")


def check_ready(game: FkGame, *, require_centres: bool = True) -> None:
    if requested(game):
        raise ConflictError("fk_map_pending", "Confirm the imported map and its border first.")
    if require_centres and arena(game) and any(not t.get("manual") for t in game.teams):
        raise ConflictError("fk_centres", "Confirm all base centres on a built map.")
    check_bases(game)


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


def prepare_hanami(game: FkGame, world: str) -> None:
    """The shipped map is known: its border and its camps need no confirmation."""
    area = Arena(x=0, z=0, side=fk_hanami.plan().side, capacity=fk_hanami.CAPACITY)
    layouts: dict[str, dict[str, object]] = {}
    for count in range(2, fk_hanami.CAPACITY + 1):
        colours = [color for _, color in DEFAULT_TEAMS[:count]]
        if len(game.teams) == count:
            colours = [str(team["color"]) for team in game.teams]
        bases = [
            {"x": c.x, "z": c.z, "radius": fk_hanami.RADIUS, "block": None, "manual": True}
            for c in fk_hanami.bases(colours)
        ]
        layouts[str(count)] = {"players": game.expected_players, "bases": bases}
    key = world.casefold()
    game.arenas = {**game.arenas, key: area.model_dump()}
    game.map_plans = {**game.map_plans, key: layouts}


def inherit(game: FkGame, world: str, copy: str) -> None:
    """A fresh copy of a map keeps its border and its plans."""
    old, new = world.casefold(), copy.casefold()
    if game.layout_world in (None, old):
        remember(game, world)
    if old in game.arenas:
        game.arenas = {**game.arenas, new: game.arenas[old]}
    if old in game.map_plans:
        game.map_plans = {**game.map_plans, new: game.map_plans[old]}


def apply_plan(game: FkGame, world: str) -> None:
    game.layout_world = world.casefold()
    count = len(game.teams)
    spots = spots_for(game, count)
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
                "block": None if arena(game) else base.get("block"),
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
    check_capacity(game, len(game.teams))


def check_bases(game: FkGame) -> None:
    area = shape(game)
    check_capacity(game, len(game.teams))
    occupied: list[tuple[int, int, int]] = []
    for team in game.teams:
        x, z = int(str(team["x"])), int(str(team["z"]))
        radius = int(str(team.get("radius", DEFAULT_BASE_RADIUS)))
        if 2 * (max(abs(x - area.x), abs(z - area.z)) + radius) >= area.side:
            raise RuleViolationError("fk_border", "A base lies outside the border.")
        if any(max(abs(x - a), abs(z - b)) <= r + radius for a, b, r in occupied):
            raise RuleViolationError("fk_overlap", "Two bases overlap.")
        occupied.append((x, z, radius))
