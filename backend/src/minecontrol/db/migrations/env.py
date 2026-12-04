"""Alembic environment.

MineControl migrates its database itself at startup (``minecontrol.db.migrate``)
and passes the connection in ``config.attributes``. Without one, this is the
developer CLI (``uv run alembic ...`` in backend/), working on the database of
the current settings (MINECONTROL_DATA_DIR).
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

from minecontrol.core.config import Settings
from minecontrol.core.paths import DataLayout
from minecontrol.db import models  # noqa: F401 - registers the tables on Base.metadata
from minecontrol.db.base import Base
from minecontrol.db.engine import build_engine


def run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,  # SQLite cannot ALTER most things: recreate tables instead
        compare_type=True,
        # Alembic assumes SQLite DDL cannot be rolled back and would commit after
        # each revision. build_engine() makes it transactional: run the whole
        # upgrade, including the foreign key check below, as one transaction.
        transactional_ddl=True,
    )
    with context.begin_transaction():
        context.run_migrations()
        # Migrations run with foreign keys off: verify before committing.
        violations = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(
                f"migration left {len(violations)} row(s) violating a foreign key "
                f"constraint, e.g. {tuple(violations[0])}"
            )


def run_from_cli() -> None:
    if context.config.config_file_name is not None:
        fileConfig(context.config.config_file_name)
    layout = DataLayout(Settings().data_dir)
    layout.ensure()
    engine = build_engine(layout.database_file, enforce_foreign_keys=False)
    try:
        with engine.connect() as connection:
            run_migrations(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Offline (--sql) migrations are not supported.")

_connection = context.config.attributes.get("connection")
if _connection is None:
    run_from_cli()
else:
    run_migrations(_connection)
