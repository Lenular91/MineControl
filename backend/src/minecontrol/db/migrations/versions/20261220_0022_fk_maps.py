"""Local Fallen Kingdom base layouts, separate from the plugin."""

from collections.abc import Sequence

from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE fk_games ADD COLUMN layout_world VARCHAR(255)")
    op.execute("ALTER TABLE fk_games ADD COLUMN map_plans JSON DEFAULT '{}' NOT NULL")


def downgrade() -> None:
    op.execute("ALTER TABLE fk_games DROP COLUMN map_plans")
    op.execute("ALTER TABLE fk_games DROP COLUMN layout_world")
