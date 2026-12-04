"""Runtime access to the database: sessions and health status."""

import logging
from dataclasses import dataclass

from alembic.runtime.migration import MigrationContext
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DatabaseStatus:
    ok: bool
    revision: str | None


class Database:
    def __init__(self, engine: Engine, *, expected_revision: str) -> None:
        self.engine = engine
        self.expected_revision = expected_revision
        self.sessions = sessionmaker(engine, expire_on_commit=False)

    def session(self) -> Session:
        return self.sessions()

    def status(self) -> DatabaseStatus:
        """Reachable and at the schema revision this MineControl expects."""
        try:
            with self.engine.connect() as connection:
                revision = MigrationContext.configure(connection).get_current_revision()
        except SQLAlchemyError:
            logger.exception("Database health check failed")
            return DatabaseStatus(ok=False, revision=None)
        return DatabaseStatus(ok=revision == self.expected_revision, revision=revision)

    def dispose(self) -> None:
        """Close pooled connections (Windows keeps the files locked otherwise)."""
        self.engine.dispose()
