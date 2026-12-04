"""FastAPI dependencies giving routes typed access to application services."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from minecontrol.db.database import Database
from minecontrol.services.system_info import SystemInfoService


def get_system_info(request: Request) -> SystemInfoService:
    service: SystemInfoService = request.app.state.system_info
    return service


def get_started_at(request: Request) -> float:
    started_at: float = request.app.state.started_at
    return started_at


def get_database(request: Request) -> Database:
    database: Database = request.app.state.database
    return database


def get_session(database: Annotated[Database, Depends(get_database)]) -> Iterator[Session]:
    """One session per request; services decide when to commit."""
    with database.session() as session:
        yield session
