"""FastAPI application factory."""

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from minecontrol import __version__
from minecontrol.api import v1
from minecontrol.api.errors import install_error_handlers
from minecontrol.api.security import LocalOnlyMiddleware, allowed_origins
from minecontrol.core.config import Settings
from minecontrol.core.paths import DataLayout
from minecontrol.services.system_info import SystemInfoService


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown.

    Startup prepares the data directory. Shutdown is where every running
    Minecraft server will be stopped gracefully (``stop`` command) before the
    backend exits.
    """
    layout: DataLayout = app.state.layout
    layout.ensure()
    app.state.started_at = time.monotonic()
    app.state.system_info = SystemInfoService(layout.root)
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build a new, fully configured application instance."""
    settings = settings or Settings()
    app = FastAPI(title="MineControl", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.layout = DataLayout(settings.data_dir)

    app.add_middleware(
        LocalOnlyMiddleware,
        allowed_origins=allowed_origins({settings.port, settings.dev_frontend_port}),
    )
    install_error_handlers(app)
    app.include_router(v1.router)
    return app
