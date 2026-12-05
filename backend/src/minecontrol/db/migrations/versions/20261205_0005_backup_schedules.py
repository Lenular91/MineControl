"""Automatic backup schedules.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "backup_schedules",
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column("interval_hours", sa.Integer(), nullable=False),
        sa.Column("keep", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "interval_hours IN (1, 6, 12, 24)",
            name=op.f("ck_backup_schedules_interval_allowed"),
        ),
        sa.CheckConstraint("keep BETWEEN 1 AND 50", name=op.f("ck_backup_schedules_keep_range")),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_backup_schedules_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("server_id", name=op.f("pk_backup_schedules")),
    )


def downgrade() -> None:
    op.drop_table("backup_schedules")
