"""The minigames MineControl can set up (ADR 0053)."""

from dataclasses import asdict

from fastapi import APIRouter

from minecontrol.schemas.minigames import MinigameResponse, MinigamesResponse
from minecontrol.services.minigames import minigames_bundle

router = APIRouter(tags=["servers"])


@router.get("/minigames", summary="The games of a minigames server, and its Minecraft version")
def list_minigames() -> MinigamesResponse:
    bundle = minigames_bundle()
    return MinigamesResponse(
        minecraft_version=bundle.minecraft_version,
        plugins=[plugin.name for plugin in bundle.plugins],
        games=[MinigameResponse(**asdict(game)) for game in bundle.games],
    )
