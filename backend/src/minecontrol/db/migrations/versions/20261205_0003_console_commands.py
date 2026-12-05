"""Console command history.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "console_commands",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column("sent_at", sa.DateTime(), nullable=False),
        sa.Column("command", sa.String(length=1000), nullable=False),
        sa.CheckConstraint(
            "length(command) BETWEEN 1 AND 1000",
            name=op.f("ck_console_commands_command_length"),
        ),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_console_commands_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_console_commands")),
    )
    op.create_index(op.f("ix_console_commands_server_id"), "console_commands", ["server_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_console_commands_server_id"), table_name="console_commands")
    op.drop_table("console_commands")
