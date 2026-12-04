"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from minecontrol import __version__
from minecontrol.core.config import Settings
from minecontrol.core.paths import DataLayout


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown.

    Startup prepares the data directory. Shutdown is where every running
    Minecraft server will be stopped gracefully (``stop`` command) before the
    backend exits.
    """
    layout: DataLayout = app.state.layout
    layout.ensure()
    yield


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build a new, fully configured application instance."""
    settings = settings or Settings()
    app = FastAPI(title="MineControl", version=__version__, lifespan=lifespan)
    app.state.settings = settings
    app.state.layout = DataLayout(settings.data_dir)
    return app
