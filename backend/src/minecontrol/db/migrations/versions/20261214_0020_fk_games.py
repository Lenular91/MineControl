"""Fallen Kingdom games (ADR 0042).

Revision ID: 0020
Revises: 0019
Create Date: 2026-12-14

One row per server made for Fallen Kingdom; deleted with it. Its pre-game
backup link is cleared when that backup goes.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: str | None = "0019"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "fk_games",
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column(
            "combat",
            sa.Enum(
                "modern",
                "modern_old_combat",
                "legacy",
                name="fk_combat",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("expected_players", sa.Integer(), nullable=False),
        sa.Column("border_side", sa.Integer(), nullable=False),
        sa.Column("game_master", sa.String(length=16), nullable=True),
        sa.Column("teams", sa.JSON(), nullable=False),
        sa.Column("rules", sa.JSON(), nullable=False),
        sa.Column("rules_pending", sa.Boolean(), nullable=False),
        sa.Column("prepared_teams", sa.JSON(), nullable=False),
        sa.Column("pregame_backup_id", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "expected_players BETWEEN 2 AND 40",
            name=op.f("ck_fk_games_expected_players_range"),
        ),
        sa.CheckConstraint(
            "border_side BETWEEN 500 AND 2000", name=op.f("ck_fk_games_border_side_range")
        ),
        sa.ForeignKeyConstraint(
            ["pregame_backup_id"],
            ["backups.id"],
            name=op.f("fk_fk_games_pregame_backup_id_backups"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_fk_games_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("server_id", name=op.f("pk_fk_games")),
    )


def downgrade() -> None:
    op.drop_table("fk_games")
