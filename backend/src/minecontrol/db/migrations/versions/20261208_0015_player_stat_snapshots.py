"""Daily snapshots of players' statistics (ADR 0033).

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-08

One row per player and snapshot: the normalized statistics, zlib-compressed.
Deleted with their server.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "player_stat_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column("uuid", sa.String(length=36), nullable=False),
        sa.Column("taken_at", sa.DateTime(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_player_stat_snapshots_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_player_stat_snapshots")),
        sa.UniqueConstraint(
            "server_id", "uuid", "taken_at", name=op.f("uq_player_stat_snapshots_server_id")
        ),
    )


def downgrade() -> None:
    op.drop_table("player_stat_snapshots")
