"""NeoForge servers: a fourth software (ADR 0026).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-07

``loader_version`` (revision 0009) keeps the NeoForge build installed. The
software CHECK constraint is widened by rebuilding the table from its own
stored definition, as in revision 0009 (keeps the NOCASE collation of
``name``; migrations run with foreign keys off, then checked).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_CHECK = "CHECK (software IN ('vanilla', 'paper', 'fabric'))"
NEW_CHECK = "CHECK (software IN ('vanilla', 'paper', 'fabric', 'neoforge'))"


# Revision 0009 renamed the rebuilt table: SQLite now stores its name quoted.
HEADERS = ('CREATE TABLE "servers" (', "CREATE TABLE servers (")
OLD_TYPE = "software VARCHAR(7) NOT NULL"  # the longest name was "vanilla"
NEW_TYPE = "software VARCHAR(8) NOT NULL"


def _rebuild(old: str, new: str, old_type: str, new_type: str) -> None:
    connection = op.get_bind()
    sql = connection.exec_driver_sql(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'servers'"
    ).scalar_one()
    header = next((header for header in HEADERS if sql.startswith(header)), None)
    if header is None or sql.count(old) != 1 or sql.count(old_type) != 1:
        raise RuntimeError("Unexpected definition of the servers table.")
    rebuilt = (
        sql.replace(old, new)
        .replace(old_type, new_type)
        .replace(header, "CREATE TABLE servers_new (", 1)
    )
    op.execute(rebuilt)
    op.execute("INSERT INTO servers_new SELECT * FROM servers")
    op.execute("DROP TABLE servers")
    op.execute("ALTER TABLE servers_new RENAME TO servers")


def upgrade() -> None:
    _rebuild(OLD_CHECK, NEW_CHECK, OLD_TYPE, NEW_TYPE)


def downgrade() -> None:
    connection = op.get_bind()
    neoforge = connection.exec_driver_sql(
        "SELECT count(*) FROM servers WHERE software = 'neoforge'"
    ).scalar_one()
    if neoforge:
        raise RuntimeError("NeoForge servers exist: delete them before downgrading.")
    _rebuild(NEW_CHECK, OLD_CHECK, NEW_TYPE, OLD_TYPE)
