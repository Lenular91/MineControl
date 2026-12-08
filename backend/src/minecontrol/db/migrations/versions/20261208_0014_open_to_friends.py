"""Open to friends: a server's port opened on the box by UPnP, off (ADR 0032).

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-08

A plain ``ALTER TABLE``, as in 0008: rebuilding ``servers`` in batch mode
would lose the NOCASE collation of its ``name`` column.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE servers ADD COLUMN open_to_friends BOOLEAN DEFAULT 0 NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE servers DROP COLUMN open_to_friends")
