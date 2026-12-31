"""The minigames MineControl can set up (ADR 0053), and an evening on them (ADR 0054)."""

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response, status

from minecontrol.api.deps import SessionDep, get_server_installer
from minecontrol.api.v1.files import ManagerDep
from minecontrol.api.v1.servers import ServerId
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.minigames import (
    EveningResponse,
    FilesCheckResponse,
    GoBackRequest,
    MinigameResponse,
    MinigamesResponse,
    SendRequest,
    TitlesRequest,
    UpdateRequest,
    UpdateResponse,
    UpdatesResponse,
)
from minecontrol.services.errors import ConflictError
from minecontrol.services.minigames import minigames_bundle
from minecontrol.services.minigames_evening import MinigamesEvening
from minecontrol.services.minigames_update import MinigamesUpdates
from minecontrol.services.server_installs import ServerInstaller

router = APIRouter(tags=["minigames"])


def get_evening(request: Request) -> MinigamesEvening:
    service: MinigamesEvening = request.app.state.minigames_evening
    return service


EveningDep = Annotated[MinigamesEvening, Depends(get_evening)]


def get_updates(request: Request) -> MinigamesUpdates:
    service: MinigamesUpdates = request.app.state.minigames_updates
    return service


UpdatesDep = Annotated[MinigamesUpdates, Depends(get_updates)]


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


_UPDATE = (
    "server_running, update_running, install_running, backup_running, world_busy, "
    "server_files_in_use, update_damaged"
)


@router.post(
    "/servers/{server_id}/minigames/update",
    summary="Install this version's minigames files, on a stopped server",
    responses={
        **_responses(f"{_UPDATE}, minigames_plugin_missing"),
        422: {"model": ErrorResponse, "description": "insufficient_disk_space"},
        503: {"model": ErrorResponse, "description": "minigames_plugin_unavailable"},
    },
)
def update_server_minigames(
    server_id: ServerId,
    service: EveningDep,
    updates: UpdatesDep,
    files: ManagerDep,
    installer: Annotated[ServerInstaller, Depends(get_server_installer)],
    body: UpdateRequest | None = None,
) -> EveningResponse:
    updates.update(
        server_id,
        files,
        installer.add_minigames_plugins,
        backup=body is not None and body.backup,
    )
    return EveningResponse.build(service.view(server_id))


@router.get(
    "/servers/{server_id}/minigames/updates",
    summary="The installed version, the one before, and the journal of the updates",
    responses=_responses(),
)
def list_minigames_updates(
    server_id: ServerId, service: EveningDep, updates: UpdatesDep, session: SessionDep
) -> UpdatesResponse:
    service.require(server_id)
    installed, previous = updates.revisions(server_id)
    return UpdatesResponse(
        installed_revision=installed,
        available_revision=minigames_bundle().revision,
        previous_revision=previous,
        step=updates.step(server_id),
        history=[UpdateResponse.model_validate(row) for row in updates.history(session, server_id)],
    )


@router.post(
    "/servers/{server_id}/minigames/go-back",
    summary="Put back the files that the last update replaced, on a stopped server",
    responses={
        **_responses(f"{_UPDATE}, no_previous_version"),
        422: {"model": ErrorResponse, "description": "insufficient_disk_space"},
    },
)
def go_back_to_previous_minigames(
    server_id: ServerId,
    body: GoBackRequest,
    service: EveningDep,
    updates: UpdatesDep,
    files: ManagerDep,
) -> EveningResponse:
    updates.go_back(server_id, files, body.revision)
    return EveningResponse.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/minigames/check",
    summary="Read every file of the data pack and compare it with this version's",
    responses=_responses("update_running, other_revision"),
)
def check_minigames_files(
    server_id: ServerId, service: EveningDep, updates: UpdatesDep
) -> FilesCheckResponse:
    service.require(server_id)
    if updates.step(server_id) is not None:
        raise ConflictError("update_running", "This server is being updated.")
    found = updates.check(server_id)
    if found is None:
        raise ConflictError("other_revision", "The files of this server are another version.")
    return FilesCheckResponse.model_validate(found)
