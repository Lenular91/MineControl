"""Rounds and evenings of the minigames servers (ADR 0054)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: str | None = "0026"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE servers ADD COLUMN evening_started_at DATETIME")
    op.create_table(
        "minigame_rounds",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column("game", sa.String(length=32), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=False),
        sa.Column("results", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_minigame_rounds_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_minigame_rounds")),
    )
    op.create_index(
        "ix_minigame_rounds_server_id_ended_at", "minigame_rounds", ["server_id", "ended_at"]
    )


def downgrade() -> None:
    op.drop_table("minigame_rounds")
    op.execute("ALTER TABLE servers DROP COLUMN evening_started_at")
