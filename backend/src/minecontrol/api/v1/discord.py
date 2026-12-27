"""A server's Discord channel: its state and the evening's results (ADR 0075)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from minecontrol.api.v1.servers import ServerId
from minecontrol.schemas.discord import (
    DiscordConnectRequest,
    DiscordOptionsRequest,
    DiscordResponse,
)
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.services.discord_posts import DiscordPosts

router = APIRouter(tags=["discord"])


def get_discord(request: Request) -> DiscordPosts:
    service: DiscordPosts = request.app.state.discord
    return service


DiscordDep = Annotated[DiscordPosts, Depends(get_discord)]


def _responses(
    conflicts: str = "", *, missing: str = "", invalid: str = "", calls: bool = False
) -> dict[int | str, dict[str, Any]]:
    responses: dict[int | str, dict[str, Any]] = {
        404: {"model": ErrorResponse, "description": f"server_not_found{missing}"}
    }
    if conflicts:
        responses[409] = {"model": ErrorResponse, "description": conflicts}
    if invalid:
        responses[422] = {"model": ErrorResponse, "description": invalid}
    if calls:
        responses[503] = {"model": ErrorResponse, "description": "discord_unreachable"}
    return responses


@router.get(
    "/servers/{server_id}/discord",
    summary="What the server writes on Discord",
    responses=_responses(),
)
def get_server_discord(server_id: ServerId, service: DiscordDep) -> DiscordResponse:
    return DiscordResponse.build(service.view(server_id))


@router.put(
    "/servers/{server_id}/discord",
    summary="Connect a channel with its webhook's link, checked with Discord",
    responses=_responses(
        "discord_webhook_gone, discord_refused", invalid="discord_link_invalid", calls=True
    ),
)
def connect_server_discord(
    server_id: ServerId, body: DiscordConnectRequest, service: DiscordDep
) -> DiscordResponse:
    service.connect(server_id, body.url.get_secret_value())
    return DiscordResponse.build(service.view(server_id))


@router.patch(
    "/servers/{server_id}/discord",
    summary="Choose what is written; without its option, the state is taken away",
    responses=_responses(
        "discord_not_connected, discord_refused", missing=", not_minigames", calls=True
    ),
)
def set_server_discord(
    server_id: ServerId, body: DiscordOptionsRequest, service: DiscordDep
) -> DiscordResponse:
    service.configure(server_id, state=body.state, results=body.results)
    return DiscordResponse.build(service.view(server_id))


@router.delete(
    "/servers/{server_id}/discord",
    summary="Forget the link; the state is taken away, the results stay",
    responses=_responses(),
)
def disconnect_server_discord(server_id: ServerId, service: DiscordDep) -> DiscordResponse:
    service.disconnect(server_id)
    return DiscordResponse.build(service.view(server_id))


@router.post(
    "/servers/{server_id}/discord/results",
    summary="Publish the evening's ranking now",
    responses=_responses(
        "discord_not_connected, discord_nothing_to_publish, discord_webhook_gone, discord_refused",
        calls=True,
    ),
)
def publish_discord_results(server_id: ServerId, service: DiscordDep) -> DiscordResponse:
    service.publish(server_id)
    return DiscordResponse.build(service.view(server_id))
