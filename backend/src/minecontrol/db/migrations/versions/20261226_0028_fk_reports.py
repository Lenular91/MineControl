"""Scores of the finished Fallen Kingdom games, and folders put back before one (ADR 0068)."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0028"
down_revision: str | None = "0027"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE fk_games ADD COLUMN rewound BOOLEAN DEFAULT 0 NOT NULL")
    op.create_table(
        "fk_reports",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=False),
        sa.Column("saved_at", sa.DateTime(), nullable=False),
        sa.Column("day", sa.Integer(), nullable=True),
        sa.Column("winner", sa.String(length=32), nullable=True),
        sa.Column("teams", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_fk_reports_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fk_reports")),
        sa.UniqueConstraint("server_id", "saved_at", name=op.f("uq_fk_reports_server_id")),
    )


def downgrade() -> None:
    op.drop_table("fk_reports")
    op.execute("ALTER TABLE fk_games DROP COLUMN rewound")
