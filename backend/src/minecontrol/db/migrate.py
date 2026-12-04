"""Bring the database schema to the latest revision at startup.

1. Read the current revision. Up to date → nothing to do.
2. Unknown revision (database written by a newer MineControl) → refuse to start
   rather than run old code against a newer schema.
3. Existing database → consistent copy with SQLite's backup API (safe with
   WAL) into the backup directory; the last ``MAX_BACKUPS`` copies are kept.
4. Upgrade in a single transaction, foreign keys off (see ``build_engine``),
   checked with ``PRAGMA foreign_key_check`` before commit (see ``env.py``).
"""

import logging
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from alembic.script.revision import RevisionError
from alembic.util import CommandError

from minecontrol.db.engine import build_engine

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
MAX_BACKUPS = 5


class DatabaseMigrationError(RuntimeError):
    """The database cannot be brought to the expected schema."""


def _ini_value(path: Path) -> str:
    return str(path).replace("%", "%%")  # Alembic options use configparser interpolation


def alembic_config(*, versions_dir: Path | None = None) -> Config:
    config = Config()
    config.set_main_option("script_location", _ini_value(MIGRATIONS_DIR))
    config.set_main_option("path_separator", "os")
    if versions_dir is not None:
        config.set_main_option("version_locations", _ini_value(versions_dir))
    return config


def head_revision(*, versions_dir: Path | None = None) -> str:
    head = ScriptDirectory.from_config(alembic_config(versions_dir=versions_dir)).get_current_head()
    if head is None:
        raise DatabaseMigrationError("No database migration found.")
    return head


def _is_known(script: ScriptDirectory, revision: str) -> bool:
    try:
        return script.get_revision(revision) is not None
    except (RevisionError, CommandError):
        return False


def backup_database(database_file: Path, backup_dir: Path, revision: str | None) -> Path:
    """Copy ``database_file`` (including WAL content) and prune old copies."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    target = backup_dir / f"minecontrol-{stamp}-rev-{revision or 'none'}.db"
    with (
        closing(sqlite3.connect(database_file)) as source,
        closing(sqlite3.connect(target)) as destination,
    ):
        source.backup(destination)
    for old in sorted(backup_dir.glob("minecontrol-*.db"))[:-MAX_BACKUPS]:
        old.unlink()
    return target


def migrate_database(
    database_file: Path, backup_dir: Path, *, versions_dir: Path | None = None
) -> str:
    """Upgrade ``database_file`` to the head revision and return that revision."""
    config = alembic_config(versions_dir=versions_dir)
    script = ScriptDirectory.from_config(config)
    head = head_revision(versions_dir=versions_dir)
    existed = database_file.is_file() and database_file.stat().st_size > 0

    engine = build_engine(database_file, enforce_foreign_keys=False)
    try:
        with engine.connect() as connection:
            current = MigrationContext.configure(connection).get_current_revision()
            connection.rollback()
            if current == head:
                return head
            if current is not None and not _is_known(script, current):
                raise DatabaseMigrationError(
                    f"The database {database_file} is at revision {current!r}, written by a "
                    "newer version of MineControl. Update MineControl to open it."
                )

            backup = backup_database(database_file, backup_dir, current) if existed else None
            if backup is not None:
                logger.info("Database copied to %s before upgrade", backup)

            config.attributes["connection"] = connection
            try:
                command.upgrade(config, "head")
            except Exception as exc:
                connection.rollback()
                hint = f" A copy taken before the upgrade is at {backup}." if backup else ""
                raise DatabaseMigrationError(
                    f"Database upgrade from {current!r} to {head!r} failed: {exc}.{hint}"
                ) from exc
    finally:
        engine.dispose()

    logger.info("Database schema upgraded from %r to %r", current, head)
    return head
