"""Java options of each server; existing servers keep the standard ones.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-05

A plain ``ALTER TABLE``: rebuilding ``servers`` in batch mode would lose the
NOCASE collation of its ``name`` column, which SQLite does not reflect.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE servers ADD COLUMN jvm_profile VARCHAR(9) DEFAULT 'standard' NOT NULL "
        "CONSTRAINT ck_servers_jvm_profile CHECK (jvm_profile IN ('standard', 'optimized'))"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE servers DROP COLUMN jvm_profile")
