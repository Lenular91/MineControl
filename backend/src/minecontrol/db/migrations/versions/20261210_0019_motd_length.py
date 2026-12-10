"""A two-line MOTD with colour codes (ADR 0040).

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-10

The colour codes count in the MOTD's length: ``VARCHAR(256)`` instead of 150.
The table is rebuilt from its own stored definition, as in revisions 0009,
0011 and 0012 (keeps the NOCASE collation of ``name`` and the CHECKs).
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = "motd VARCHAR(150)"
NEW = "motd VARCHAR(256)"
HEADERS = ('CREATE TABLE "servers" (', "CREATE TABLE servers (")


def _rebuild(old: str, new: str) -> None:
    connection = op.get_bind()
    sql = connection.exec_driver_sql(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'servers'"
    ).scalar_one()
    header = next((header for header in HEADERS if sql.startswith(header)), None)
    if header is None or sql.count(old) != 1:
        raise RuntimeError("Unexpected definition of the servers table.")
    rebuilt = sql.replace(old, new).replace(header, "CREATE TABLE servers_new (", 1)
    op.execute(rebuilt)
    op.execute("INSERT INTO servers_new SELECT * FROM servers")
    op.execute("DROP TABLE servers")
    op.execute("ALTER TABLE servers_new RENAME TO servers")


def upgrade() -> None:
    _rebuild(OLD, NEW)


def downgrade() -> None:
    connection = op.get_bind()
    longer = connection.exec_driver_sql(
        "SELECT count(*) FROM servers WHERE length(motd) > 150"
    ).scalar_one()
    if longer:
        raise RuntimeError("Some MOTDs are longer than 150 characters: shorten them first.")
    _rebuild(NEW, OLD)
