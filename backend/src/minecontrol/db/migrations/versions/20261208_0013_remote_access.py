"""Remote access through a private network (ADR 0031).

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-08

``remote_access`` holds a single row (password hash, enabled, Tailscale name,
throttling); ``remote_sessions`` the SHA-256 of each signed-in device's token.
Remote access starts disabled, without a password.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "remote_access",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("password_hash", sa.String(length=200), nullable=True),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("host", sa.String(length=253), nullable=True),
        sa.Column("failed_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("locked_until", sa.DateTime(), nullable=True),
        sa.CheckConstraint("id = 1", name=op.f("ck_remote_access_single_row")),
        sa.CheckConstraint(
            "failed_attempts >= 0", name=op.f("ck_remote_access_failed_attempts_not_negative")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_remote_access")),
    )
    op.create_table(
        "remote_sessions",
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("token_hash", name=op.f("pk_remote_sessions")),
    )
    op.create_index(
        op.f("ix_remote_sessions_expires_at"), "remote_sessions", ["expires_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_remote_sessions_expires_at"), table_name="remote_sessions")
    op.drop_table("remote_sessions")
    op.drop_table("remote_access")
