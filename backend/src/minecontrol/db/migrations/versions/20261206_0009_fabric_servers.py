"""Fabric servers: a third software, and the loader version (ADR 0024).

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-06

SQLite cannot change a CHECK constraint, and Alembic's batch mode would lose
the NOCASE collation of ``name``. The table is rebuilt by hand from its own
stored definition, with only the allowed software values changed (SQLite's
documented procedure; migrations run with foreign keys off, then checked).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_CHECK = "CHECK (software IN ('vanilla', 'paper'))"
NEW_CHECK = "CHECK (software IN ('vanilla', 'paper', 'fabric'))"


def _rebuild(old: str, new: str) -> None:
    connection = op.get_bind()
    sql = connection.exec_driver_sql(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'servers'"
    ).scalar_one()
    if sql.count(old) != 1 or not sql.startswith("CREATE TABLE servers ("):
        raise RuntimeError("Unexpected definition of the servers table.")
    rebuilt = sql.replace(old, new).replace(
        "CREATE TABLE servers (", "CREATE TABLE servers_new (", 1
    )
    op.execute(rebuilt)
    op.execute("INSERT INTO servers_new SELECT * FROM servers")
    op.execute("DROP TABLE servers")
    op.execute("ALTER TABLE servers_new RENAME TO servers")


def upgrade() -> None:
    _rebuild(OLD_CHECK, NEW_CHECK)
    op.execute("ALTER TABLE servers ADD COLUMN loader_version VARCHAR(64)")


def downgrade() -> None:
    connection = op.get_bind()
    fabric = connection.exec_driver_sql(
        "SELECT count(*) FROM servers WHERE software = 'fabric'"
    ).scalar_one()
    if fabric:
        raise RuntimeError("Fabric servers exist: delete them before downgrading.")
    op.execute("ALTER TABLE servers DROP COLUMN loader_version")
    _rebuild(NEW_CHECK, OLD_CHECK)
