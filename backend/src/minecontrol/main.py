"""FastAPI application factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from minecontrol import __version__


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Application startup and shutdown.

    Shutdown is where every running Minecraft server will be stopped
    gracefully (``stop`` command) before the backend exits.
    """
    yield


def create_app() -> FastAPI:
    """Build a new, fully configured application instance."""
    return FastAPI(title="MineControl", version=__version__, lifespan=lifespan)
