"""The game master's controls of a Fallen Kingdom server (ADR 0042)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Request

from minecontrol.api.v1.servers import ServerId
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.fallen_kingdom import (
    FkArenaUpdate,
    FkBaseCommand,
    FkPlayersUpdate,
    FkPresetRequest,
    FkReplayRequest,
    FkRulesUpdate,
    FkScanChoice,
    FkSplitRequest,
    FkStepView,
    FkTeamsUpdate,
    FkToolRequest,
    FkTourRequest,
    FkView,
)
from minecontrol.services import fk_steward as steward
from minecontrol.services.fallen_kingdom import FallenKingdom
from minecontrol.services.fk_commands import GameAction
from minecontrol.services.fk_events import Announcement, Automatic, Prize, Spot
from minecontrol.services.fk_terrain import Survey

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
    "invalid_wall_block, duplicate_team, duplicate_player, game_master_in_team, too_many_teams"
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


@router.post(
    "/servers/{server_id}/fk/tools",
    status_code=204,
    summary="Send a validated clickable FK action to the online game master",
    responses=_NOT_FOUND,
)
def fk_tool(server_id: ServerId, body: FkToolRequest, service: FkDep) -> None:
    service.tool(server_id, body.tool, body.value, body.line, body.color)


@router.put("/servers/{server_id}/fk/arena", responses=_NOT_FOUND)
def put_arena(server_id: ServerId, body: FkArenaUpdate, service: FkDep) -> FkView:
    service.set_arena(server_id, body.world, body.arena)
    return FkView.build(service.view(server_id))


@router.post("/servers/{server_id}/fk/chat", status_code=204, responses=_NOT_FOUND)
def fk_chat(server_id: ServerId, body: Announcement, service: FkDep) -> None:
    service.announce(server_id, body)


@router.put("/servers/{server_id}/fk/automatic", status_code=204, responses=_NOT_FOUND)
def fk_automatic(server_id: ServerId, body: Automatic, service: FkDep) -> None:
    service.automatic(server_id, body.enabled)


@router.get("/servers/{server_id}/fk/spot", responses=_NOT_FOUND)
def fk_spot(server_id: ServerId, service: FkDep) -> Spot:
    return service.suggest(server_id)


@router.post("/servers/{server_id}/fk/prize", status_code=204, responses=_NOT_FOUND)
def fk_prize(server_id: ServerId, body: Prize, service: FkDep) -> None:
    service.schedule(server_id, body)


@router.delete("/servers/{server_id}/fk/prize", status_code=204, responses=_NOT_FOUND)
def fk_cancel_prize(server_id: ServerId, service: FkDep) -> None:
    service.cancel_prize(server_id)


@router.get("/servers/{server_id}/fk/terrain", responses=_NOT_FOUND)
def fk_terrain(server_id: ServerId, service: FkDep) -> Survey:
    return service.terrain(server_id)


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


@router.get("/servers/{server_id}/fk/module")
def module(server_id: ServerId, service: FkDep) -> steward.Module:
    return service.module(server_id)


@router.post("/servers/{server_id}/fk/module")
def install_module(server_id: ServerId, service: FkDep) -> steward.Module:
    return service.module(server_id, True)


@router.post("/servers/{server_id}/fk/tp", status_code=204)
def teleport(server_id: ServerId, body: steward.Teleport, service: FkDep) -> None:
    service.interact(server_id, body)


@router.post("/servers/{server_id}/fk/locks", status_code=204)
def send_lock(server_id: ServerId, body: steward.Lock, service: FkDep) -> None:
    service.interact(server_id, body)


@router.post("/servers/{server_id}/fk/scan")
def live_scan(server_id: ServerId, service: FkDep) -> steward.Scan:
    return steward.Scan.model_validate(service.observe(server_id, "scan"))


@router.post("/servers/{server_id}/fk/locks/{chest}")
def read_chest(server_id: ServerId, chest: str, service: FkDep) -> steward.Inventory:
    return steward.Inventory.model_validate(service.observe(server_id, "open", chest))


@router.put("/servers/{server_id}/fk/locks/{chest}")
def fill_chest(
    server_id: ServerId, chest: str, body: steward.Inventory, service: FkDep
) -> steward.Inventory:
    return steward.Inventory.model_validate(service.observe(server_id, "save", chest, body))
