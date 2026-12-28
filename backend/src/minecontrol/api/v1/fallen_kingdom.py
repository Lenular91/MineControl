"""The game master's controls of a Fallen Kingdom server (ADR 0042)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from minecontrol.api.v1.servers import ServerId
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.fallen_kingdom import (
    FkArenaUpdate,
    FkBaseCommand,
    FkJoinRequest,
    FkLockRequest,
    FkPlayersUpdate,
    FkPreloadPlanView,
    FkPresetRequest,
    FkReplayRequest,
    FkRulesUpdate,
    FkScanChoice,
    FkSplitRequest,
    FkSpotView,
    FkStepView,
    FkTeamsUpdate,
    FkToolRequest,
    FkTourRequest,
    FkView,
)
from minecontrol.services.errors import NotFoundError
from minecontrol.services.fallen_kingdom import FallenKingdom
from minecontrol.services.fk_chests import ChestContent, LockedChest
from minecontrol.services.fk_commands import GameAction
from minecontrol.services.fk_events import Announcement, Automatic
from minecontrol.services.fk_items import Catalog, ItemInfo
from minecontrol.services.fk_terrain import Survey
from minecontrol.services.fk_watch import FkRoster

router = APIRouter(tags=["fallen-kingdom"])


def get_fallen_kingdom(request: Request) -> FallenKingdom:
    service: FallenKingdom = request.app.state.fallen_kingdom
    return service


FkDep = Annotated[FallenKingdom, Depends(get_fallen_kingdom)]
TeamName = Annotated[str, Path(pattern=r"^[A-Za-z0-9_]{1,16}$", description="Team name")]

_NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "server_not_found, not_fallen_kingdom"}
}
_NAMES = (
    "invalid_team_name, invalid_player_name, invalid_team_color, invalid_base_radius, "
    "invalid_wall_block, duplicate_team, duplicate_player, too_many_teams"
)


@router.get(
    "/servers/{server_id}/fk",
    summary="The Fallen Kingdom set-up and the game's state read from the console",
    responses=_NOT_FOUND,
)
def get_fk(server_id: ServerId, service: FkDep) -> FkView:
    return FkView.build(service.view(server_id))


@router.put(
    "/servers/{server_id}/fk/teams",
    summary="Save the teams, their players and bases, and the game master",
    responses={**_NOT_FOUND, 422: {"model": ErrorResponse, "description": _NAMES}},
)
def put_fk_teams(server_id: ServerId, body: FkTeamsUpdate, service: FkDep) -> FkView:
    service.set_teams(
        server_id, body.game_master, [team.team() for team in body.teams], body.expected_world
    )
    return FkView.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/fk/teams/split",
    summary="New teams for a proposed split: default names and colours, nobody placed",
    responses={**_NOT_FOUND, 422: {"model": ErrorResponse, "description": "invalid_split"}},
)
def split_fk_teams(server_id: ServerId, body: FkSplitRequest, service: FkDep) -> FkView:
    service.split(server_id, body.sizes)
    return FkView.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/fk/teams/shuffle",
    summary="Spread the whitelisted players, game master aside, over the teams at random",
    responses={**_NOT_FOUND, 409: {"model": ErrorResponse, "description": "no_teams"}},
)
def shuffle_fk_teams(server_id: ServerId, service: FkDep) -> FkView:
    service.shuffle(server_id)
    return FkView.build(service.view(server_id))


@router.put(
    "/servers/{server_id}/fk/players",
    summary="Change the expected players: map size, slots and proposed bases follow",
    responses=_NOT_FOUND,
)
def put_fk_players(server_id: ServerId, body: FkPlayersUpdate, service: FkDep) -> FkView:
    service.set_players(server_id, body.expected_players, body.teams)
    return FkView.build(service.view(server_id))


@router.put(
    "/servers/{server_id}/fk/rules",
    summary="Save rules; sent now if the server is up, else once it is ready",
    responses={
        **_NOT_FOUND,
        422: {"model": ErrorResponse, "description": "invalid_rule, invalid_rule_value"},
    },
)
def put_fk_rules(server_id: ServerId, body: FkRulesUpdate, service: FkDep) -> FkView:
    service.set_rules(server_id, body.rules)
    return FkView.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/fk/rules/preset",
    summary="Apply a preset: classique or rapide",
    responses=_NOT_FOUND,
)
def preset_fk_rules(server_id: ServerId, body: FkPresetRequest, service: FkDep) -> FkView:
    service.preset(server_id, body.preset)
    return FkView.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/fk/prepare",
    summary="Send the set-up to the plugin: language, border, game master, teams, rules",
    responses={
        **_NOT_FOUND,
        409: {"model": ErrorResponse, "description": "server_not_running, game_started"},
        422: {"model": ErrorResponse, "description": _NAMES},
    },
)
def prepare_fk(server_id: ServerId, service: FkDep) -> list[FkStepView]:
    return [FkStepView.build(step) for step in service.prepare(server_id)]


@router.post(
    "/servers/{server_id}/fk/bases/{team}/go",
    summary="Take the game master to the team's base spot and send them the link to set it",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, not_fallen_kingdom, fk_team_not_found",
        },
        409: {
            "model": ErrorResponse,
            "description": "server_not_running, no_game_master, game_master_offline",
        },
    },
)
def go_to_fk_base(server_id: ServerId, team: TeamName, service: FkDep) -> FkBaseCommand:
    return FkBaseCommand(command=service.go_to_base(server_id, team))


@router.post(
    "/servers/{server_id}/fk/game/{action}",
    summary="Start (after a backup « Avant la partie »), pause, resume or stop the game",
    responses={
        **_NOT_FOUND,
        409: {
            "model": ErrorResponse,
            "description": "server_not_running, game_launching, backup_running",
        },
    },
)
def fk_game_action(server_id: ServerId, action: GameAction, service: FkDep) -> FkView:
    service.game(server_id, action)
    return FkView.build(service.view(server_id))


@router.get("/servers/{server_id}/fk/preload", responses=_NOT_FOUND)
def fk_preload_plan(server_id: ServerId, service: FkDep) -> FkPreloadPlanView:
    """The chunks that launching loads around the bases, and those not generated yet."""
    return FkPreloadPlanView.build(service.preload_plan(server_id))


@router.post(
    "/servers/{server_id}/fk/preload",
    summary="Generate the terrain around the bases without starting the game",
    responses={
        **_NOT_FOUND,
        409: {
            "model": ErrorResponse,
            "description": "server_not_running, game_launching, game_started, fk_preload_version",
        },
    },
)
def fk_generate_bases(server_id: ServerId, service: FkDep) -> FkView:
    service.generate_bases(server_id)
    return FkView.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/fk/preload/skip",
    summary="Stop loading the bases; a launch goes on without waiting",
    responses={**_NOT_FOUND, 409: {"model": ErrorResponse, "description": "fk_no_preload"}},
)
def fk_skip_preload(server_id: ServerId, service: FkDep) -> FkView:
    service.skip_preload(server_id)
    return FkView.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/fk/replay",
    summary="Put the server back as it was before the game (stopped server, confirmed)",
    responses={
        404: {
            "model": ErrorResponse,
            "description": "server_not_found, not_fallen_kingdom, backup_not_found",
        },
        409: {
            "model": ErrorResponse,
            "description": "server_running, no_pregame_backup, backup_running, "
            "backup_version_mismatch",
        },
        422: {"model": ErrorResponse, "description": "confirmation_mismatch"},
    },
)
def replay_fk(server_id: ServerId, body: FkReplayRequest, service: FkDep) -> FkView:
    service.replay(server_id, body.confirm)
    return FkView.build(service.view(server_id))


@router.post("/servers/{server_id}/fk/roster", responses=_NOT_FOUND)
def fk_roster(server_id: ServerId, service: FkDep, locate: bool = False) -> FkRoster:
    """Online players. Only query Minecraft for positions when explicitly requested."""
    return service.roster(server_id, locate=locate)


@router.post("/servers/{server_id}/fk/join", status_code=204, responses=_NOT_FOUND)
def fk_join(server_id: ServerId, body: FkJoinRequest, service: FkDep) -> None:
    """Move the connected game master to another online player."""
    service.join_player(server_id, body.target)


@router.post(
    "/servers/{server_id}/fk/tools",
    status_code=204,
    summary="Edit the FK scoreboard, or send the game master a clickable FK action",
    responses=_NOT_FOUND,
)
def fk_tool(server_id: ServerId, body: FkToolRequest, service: FkDep) -> None:
    service.tool(server_id, body.tool, body.value, body.line, body.color)


@router.put("/servers/{server_id}/fk/arena", responses=_NOT_FOUND)
def put_arena(server_id: ServerId, body: FkArenaUpdate, service: FkDep) -> FkView:
    service.set_arena(server_id, body.world, body.arena)
    return FkView.build(service.view(server_id))


@router.put(
    "/servers/{server_id}/fk/guard",
    summary="Protect the map from the players before the game, or not",
    responses=_NOT_FOUND,
)
def fk_guard(server_id: ServerId, body: Automatic, service: FkDep) -> FkView:
    service.guard(server_id, body.enabled)
    return FkView.build(service.view(server_id))


@router.post("/servers/{server_id}/fk/chat", status_code=204, responses=_NOT_FOUND)
def fk_chat(server_id: ServerId, body: Announcement, service: FkDep) -> None:
    service.announce(server_id, body)


@router.put("/servers/{server_id}/fk/automatic", status_code=204, responses=_NOT_FOUND)
def fk_automatic(server_id: ServerId, body: Automatic, service: FkDep) -> None:
    service.automatic(server_id, body.enabled)


@router.get("/servers/{server_id}/fk/terrain", responses=_NOT_FOUND)
def fk_terrain(server_id: ServerId, service: FkDep) -> Survey:
    return service.terrain(server_id)


@router.post("/servers/{server_id}/fk/world/save", status_code=204, responses=_NOT_FOUND)
def fk_save_world(server_id: ServerId, service: FkDep) -> None:
    """On request only: the running server writes its world, before « Relire la carte »."""
    service.save_world(server_id)


@router.post("/servers/{server_id}/fk/terrain/apply", responses=_NOT_FOUND)
def fk_apply_terrain(server_id: ServerId, body: FkScanChoice, service: FkDep) -> FkView:
    service.use_sites(server_id, body.token)
    return FkView.build(service.view(server_id))


@router.post("/servers/{server_id}/fk/tour", responses=_NOT_FOUND)
def fk_tour(server_id: ServerId, body: FkTourRequest, service: FkDep) -> FkView:
    service.visit(server_id, body.world)
    return FkView.build(service.view(server_id))


@router.delete("/servers/{server_id}/fk/tour", status_code=204, responses=_NOT_FOUND)
def fk_cancel_tour(server_id: ServerId, service: FkDep) -> None:
    service.stop_visit(server_id)


@router.post("/servers/{server_id}/fk/locks", status_code=204, responses=_NOT_FOUND)
def send_lock(server_id: ServerId, body: FkLockRequest, service: FkDep) -> None:
    service.send_lock(server_id, body.day, body.seconds, body.name)


@router.get("/servers/{server_id}/fk/chests", responses=_NOT_FOUND)
def fk_chests(server_id: ServerId, service: FkDep) -> list[LockedChest]:
    return service.chests(server_id)


ChestKey = Annotated[str, Path(pattern=r"^-?\d{1,8}--?\d{1,4}--?\d{1,8}$")]


@router.post("/servers/{server_id}/fk/chests/{key}/open", responses=_NOT_FOUND)
def fk_open_chest(server_id: ServerId, key: ChestKey, service: FkDep) -> ChestContent:
    return service.open_chest(server_id, key)


@router.put("/servers/{server_id}/fk/chests/{key}", responses=_NOT_FOUND)
def fk_save_chest(
    server_id: ServerId, key: ChestKey, body: ChestContent, service: FkDep
) -> ChestContent:
    return service.save_chest(server_id, key, body)


@router.post("/servers/{server_id}/fk/chests/{key}/tp", status_code=204, responses=_NOT_FOUND)
def fk_chest_tp(server_id: ServerId, key: ChestKey, service: FkDep) -> None:
    service.chest_tp(server_id, key)


@router.get("/servers/{server_id}/fk/spots", responses=_NOT_FOUND)
def fk_spots(server_id: ServerId, service: FkDep) -> list[FkSpotView]:
    """Places prepared for lock chests; none unless the active map is the shipped one."""
    return [FkSpotView(name=s.name, x=s.x, y=s.y, z=s.z) for s in service.spots(server_id)]


@router.post("/servers/{server_id}/fk/spots/{index}/tp", status_code=204, responses=_NOT_FOUND)
def fk_spot_tp(
    server_id: ServerId, index: Annotated[int, Path(ge=0, le=999)], service: FkDep
) -> None:
    service.spot_tp(server_id, index)


def get_fk_items(request: Request) -> Catalog:
    catalog: Catalog = request.app.state.fk_items
    return catalog


ItemsDep = Annotated[Catalog, Depends(get_fk_items)]
ClientVersion = Annotated[
    str, Query(pattern=r"^[0-9][0-9a-z\-]*(?:\.[0-9a-z\-]+)*$", max_length=32)
]


@router.get("/fk/items")
def fk_items(version: ClientVersion, catalog: ItemsDep) -> list[ItemInfo]:
    """Items of the local Minecraft client; empty when it is not installed."""
    return catalog.items(version)


@router.get(
    "/fk/items/{version}/{item}.png",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}, **_NOT_FOUND},
)
def fk_item_icon(
    version: Annotated[str, Path(pattern=r"^[0-9][0-9a-z\-]*(?:\.[0-9a-z\-]+)*$", max_length=32)],
    item: Annotated[str, Path(pattern=r"^[a-z0-9_]{1,64}$")],
    catalog: ItemsDep,
) -> Response:
    icon = catalog.icon(version, item)
    if icon is None:
        raise NotFoundError("fk_item_missing", "No icon for this item.")
    return Response(
        icon, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"}
    )
