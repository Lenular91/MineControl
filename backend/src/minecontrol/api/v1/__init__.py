"""Version 1 of the REST API, mounted under ``/api/v1``."""

from fastapi import APIRouter

from minecontrol.api.v1 import (
    backups,
    catalog,
    console,
    datapacks,
    diagnostics,
    discord,
    fallen_kingdom,
    files,
    fk_reports,
    friends,
    health,
    java,
    metrics,
    minigames,
    modpacks,
    mods,
    players,
    plugins,
    pregen,
    properties,
    recommendations,
    remote,
    server_icon,
    servers,
    share,
    stats,
    system,
    transfer,
    vitals,
    worlds,
)
from minecontrol.schemas.errors import ErrorResponse

router = APIRouter(
    prefix="/api/v1",
    responses={
        400: {"model": ErrorResponse, "description": "Invalid Host header"},
        403: {"model": ErrorResponse, "description": "Origin not allowed"},
        500: {"model": ErrorResponse, "description": "Unexpected error"},
    },
)
router.include_router(health.router)
router.include_router(remote.router)
router.include_router(system.router)
router.include_router(modpacks.router)  # before /servers/{server_id}
router.include_router(transfer.router)  # /servers/import: before /servers/{server_id}
router.include_router(servers.router)
router.include_router(share.router)
router.include_router(console.router)
router.include_router(metrics.router)
router.include_router(diagnostics.router)
router.include_router(vitals.router)
router.include_router(recommendations.router)
router.include_router(players.router)
router.include_router(properties.router)
router.include_router(files.router)
router.include_router(worlds.router)
router.include_router(plugins.router)
router.include_router(mods.router)
router.include_router(backups.router)
router.include_router(friends.router)
router.include_router(discord.router)
router.include_router(stats.router)
router.include_router(datapacks.router)
router.include_router(pregen.router)
router.include_router(fallen_kingdom.router)
router.include_router(fk_reports.router)
router.include_router(minigames.router)
router.include_router(server_icon.router)
router.include_router(catalog.router)
router.include_router(java.router)
