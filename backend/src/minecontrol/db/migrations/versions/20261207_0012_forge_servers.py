"""Forge servers: a fifth software (ADR 0027).

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-07

``loader_version`` (revision 0009) keeps the Forge build installed
(``47.4.28``). The software CHECK constraint is widened by rebuilding the
table from its own stored definition, as in revisions 0009 and 0011 (keeps
the NOCASE collation of ``name``; migrations run with foreign keys off, then
checked). ``software`` stays ``VARCHAR(8)``: "forge" fits.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_CHECK = "CHECK (software IN ('vanilla', 'paper', 'fabric', 'neoforge'))"
NEW_CHECK = "CHECK (software IN ('vanilla', 'paper', 'fabric', 'neoforge', 'forge'))"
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
    _rebuild(OLD_CHECK, NEW_CHECK)


def downgrade() -> None:
    connection = op.get_bind()
    forge = connection.exec_driver_sql(
        "SELECT count(*) FROM servers WHERE software = 'forge'"
    ).scalar_one()
    if forge:
        raise RuntimeError("Forge servers exist: delete them before downgrading.")
    _rebuild(NEW_CHECK, OLD_CHECK)
