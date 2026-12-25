"""SQLite engine configured for a local, multi-threaded application.

Every new connection gets:

- ``busy_timeout``: wait for a lock (e.g. a backup reading the file) instead of
  failing immediately with "database is locked";
- ``journal_mode=WAL``: readers (dashboard, health) never block the writer;
- ``synchronous=NORMAL``: durable with WAL, much faster than FULL;
- ``foreign_keys``: SQLite does not enforce them unless asked, per connection;
- modern transaction control (``autocommit=False``, Python 3.12+): the legacy
  sqlite3 mode silently auto-commits DDL, which would leave a failed migration
  half-applied;
- a fresh transaction, that waits for its turn, at the first write: after a read,
  SQLite answers "database is locked" at once, whatever ``busy_timeout`` says, if
  another connection has written in between.

The pragmas are set before that switch: they have no effect inside a transaction.
"""

import logging
from pathlib import Path
from typing import Any

from sqlalchemy import URL, Connection, Engine, create_engine, event

logger = logging.getLogger(__name__)

BUSY_TIMEOUT_MS = 5000
_READS = ("SELECT", "PRAGMA", "EXPLAIN", "WITH")
_WRITING = "minecontrol_writing"


def build_engine(database_file: Path, *, enforce_foreign_keys: bool = True) -> Engine:
    """Engine for ``database_file``.

    ``enforce_foreign_keys=False`` is reserved for schema migrations: batch
    operations recreate tables, and dropping the old table with foreign keys
    enforced would cascade-delete rows of referencing tables.
    """
    engine = create_engine(URL.create("sqlite", database=str(database_file)))
    foreign_keys = "ON" if enforce_foreign_keys else "OFF"

    @event.listens_for(engine, "connect")
    def _configure_connection(dbapi_connection: Any, _: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
            journal_mode = cursor.execute("PRAGMA journal_mode = WAL").fetchone()[0]
            if journal_mode != "wal":
                logger.warning("SQLite WAL mode unavailable, using %r", journal_mode)
            cursor.execute("PRAGMA synchronous = NORMAL")
            cursor.execute(f"PRAGMA foreign_keys = {foreign_keys}")
        finally:
            cursor.close()
        dbapi_connection.autocommit = False

    @event.listens_for(engine, "begin")
    def _nothing_written(connection: Connection) -> None:
        connection.info[_WRITING] = False

    @event.listens_for(engine, "before_cursor_execute")
    def _start_writing(connection: Connection, cursor: Any, statement: str, *_: Any) -> None:
        if connection.info.get(_WRITING) or statement.lstrip().upper().startswith(_READS):
            return
        cursor.execute("COMMIT")  # only reads until now: nothing is saved early
        cursor.execute("BEGIN IMMEDIATE")
        connection.info[_WRITING] = True

    return engine
