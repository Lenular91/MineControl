"""Explicit permission to open a game port without a whitelist."""

from collections.abc import Sequence

from alembic import op

revision: str = "0021"
down_revision: str | None = "0020"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE servers ADD COLUMN allow_public BOOLEAN DEFAULT 0 NOT NULL")


def downgrade() -> None:
    op.execute("UPDATE servers SET open_to_friends = 0")
    op.execute("ALTER TABLE servers DROP COLUMN allow_public")
