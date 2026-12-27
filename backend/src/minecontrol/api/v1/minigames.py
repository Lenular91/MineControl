"""The minigames MineControl can set up (ADR 0053), and an evening on them (ADR 0054)."""

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response, status

from minecontrol.api.deps import get_server_installer
from minecontrol.api.v1.files import ManagerDep
from minecontrol.api.v1.servers import ServerId
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.minigames import (
    EveningResponse,
    MinigameResponse,
    MinigamesResponse,
    SendRequest,
    TitlesRequest,
)
from minecontrol.services.minigames import minigames_bundle
from minecontrol.services.minigames_evening import MinigamesEvening
from minecontrol.services.server_installs import ServerInstaller

router = APIRouter(tags=["minigames"])


def get_evening(request: Request) -> MinigamesEvening:
    service: MinigamesEvening = request.app.state.minigames_evening
    return service


EveningDep = Annotated[MinigamesEvening, Depends(get_evening)]


def _responses(conflicts: str = "") -> dict[int | str, dict[str, Any]]:
    responses: dict[int | str, dict[str, Any]] = {
        404: {"model": ErrorResponse, "description": "server_not_found, not_minigames"}
    }
    if conflicts:
        responses[409] = {"model": ErrorResponse, "description": conflicts}
    return responses


_RUNNING = "server_not_running, server_starting"


@router.get("/minigames", summary="The games of a minigames server, and its Minecraft version")
def list_minigames() -> MinigamesResponse:
    bundle = minigames_bundle()
    return MinigamesResponse(
        minecraft_version=bundle.minecraft_version,
        plugins=[plugin.name for plugin in bundle.plugins],
        games=[MinigameResponse(**asdict(game)) for game in bundle.by_category()],
    )


@router.get(
    "/servers/{server_id}/minigames",
    summary="The evening: each game's players, the scores and the rounds played",
    responses=_responses(),
)
def get_minigames_evening(server_id: ServerId, service: EveningDep) -> EveningResponse:
    return EveningResponse.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/minigames/send",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Send everyone to a game",
    responses={
        **_responses(f"{_RUNNING}, minigames_update_needed, nobody_online, minigame_running"),
        422: {"model": ErrorResponse, "description": "unknown_minigame"},
    },
)
def send_to_minigame(server_id: ServerId, body: SendRequest, service: EveningDep) -> Response:
    service.send(server_id, body.game)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/servers/{server_id}/minigames/recall",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Everyone back to the lobby; a round in progress does not count",
    responses=_responses(f"{_RUNNING}, minigames_update_needed"),
)
def recall_players(server_id: ServerId, service: EveningDep) -> Response:
    service.recall(server_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/servers/{server_id}/minigames/announce",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Show the ranking in the game's chat",
    responses=_responses(f"{_RUNNING}, no_scores"),
)
def announce_ranking(server_id: ServerId, service: EveningDep) -> Response:
    service.announce(server_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/servers/{server_id}/minigames/evenings",
    summary="A new evening: the scores start again from zero, nothing is deleted",
    responses=_responses(),
)
def start_evening(server_id: ServerId, service: EveningDep) -> EveningResponse:
    service.new_evening(server_id)
    return EveningResponse.build(service.view(server_id))


@router.put(
    "/servers/{server_id}/minigames/titles",
    summary="The players with a title before their name in game",
    responses=_responses(),
)
def set_titles(server_id: ServerId, body: TitlesRequest, service: EveningDep) -> EveningResponse:
    service.set_titles(server_id, body.founder, body.admins)
    return EveningResponse.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/minigames/update",
    summary="Install this version's minigames files, on a stopped server",
    responses={
        **_responses(
            "server_running, install_running, backup_running, server_files_in_use, "
            "minigames_plugin_missing"
        ),
        503: {"model": ErrorResponse, "description": "minigames_plugin_unavailable"},
    },
)
def update_server_minigames(
    server_id: ServerId,
    service: EveningDep,
    files: ManagerDep,
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
) -> EveningResponse:
    service.update(server_id, files, installer.add_minigames_plugins)
    return EveningResponse.build(service.view(server_id))
