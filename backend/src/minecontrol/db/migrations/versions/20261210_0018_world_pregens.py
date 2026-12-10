"""Pre-generation of a server's world by Chunky (ADR 0039).

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-10

One row per server whose world MineControl pre-generates; deleted with it.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "world_pregens",
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column("radius_blocks", sa.Integer(), nullable=False),
        sa.Column("chunks", sa.Integer(), nullable=False),
        sa.Column("percent", sa.Float(), nullable=False),
        sa.Column(
            "state",
            sa.Enum(
                "waiting",
                "running",
                "paused_players",
                "paused_user",
                "done",
                name="pregen_state",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("started", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("radius_blocks > 0", name=op.f("ck_world_pregens_radius_positive")),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_world_pregens_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("server_id", name=op.f("pk_world_pregens")),
    )


def downgrade() -> None:
    op.drop_table("world_pregens")
