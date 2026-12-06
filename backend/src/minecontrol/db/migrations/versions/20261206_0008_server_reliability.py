"""Reliability settings of each server, all off (ADR 0023).

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-06

Plain ``ALTER TABLE``s, as in 0007: rebuilding ``servers`` in batch mode would
lose the NOCASE collation of its ``name`` column.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE servers ADD COLUMN restart_on_crash BOOLEAN DEFAULT 0 NOT NULL")
    op.execute(
        "ALTER TABLE servers ADD COLUMN daily_restart_minute INTEGER "
        "CONSTRAINT ck_servers_daily_restart_minute_range CHECK "
        "(daily_restart_minute IS NULL OR daily_restart_minute BETWEEN 0 AND 1439)"
    )
    op.execute("ALTER TABLE servers ADD COLUMN start_with_app BOOLEAN DEFAULT 0 NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE servers DROP COLUMN start_with_app")
    op.execute("ALTER TABLE servers DROP COLUMN daily_restart_minute")
    op.execute("ALTER TABLE servers DROP COLUMN restart_on_crash")
