"""Titles of the players of a minigames server (ADR 0072)."""

from collections.abc import Sequence

from alembic import op

revision: str = "0029"
down_revision: str | None = "0028"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE servers ADD COLUMN founder VARCHAR(16)")
    op.execute("ALTER TABLE servers ADD COLUMN admins JSON NOT NULL DEFAULT '[]'")


def downgrade() -> None:
    op.execute("ALTER TABLE servers DROP COLUMN admins")
    op.execute("ALTER TABLE servers DROP COLUMN founder")
