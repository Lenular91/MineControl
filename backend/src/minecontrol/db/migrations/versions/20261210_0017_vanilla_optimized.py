"""Vanilla optimisé: a Fabric server shown as Vanilla (ADR 0038).

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-10

A plain ``ALTER TABLE``, as in 0014: rebuilding ``servers`` in batch mode
would lose the NOCASE collation of its ``name`` column. Existing servers are
not optimized.
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0017"
down_revision: str | None = "0016"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE servers ADD COLUMN vanilla_optimized BOOLEAN DEFAULT 0 NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE servers DROP COLUMN vanilla_optimized")
