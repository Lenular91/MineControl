"""Remember match formats, original maps, sent players and FK backup state."""

from collections.abc import Sequence

from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE fk_games ADD COLUMN target_teams INTEGER")
    op.execute("ALTER TABLE fk_games ADD COLUMN sent_setup JSON")
    op.execute("ALTER TABLE fk_games ADD COLUMN sent_roster JSON DEFAULT '{}' NOT NULL")
    op.execute("ALTER TABLE fk_games ADD COLUMN originals JSON DEFAULT '{}' NOT NULL")
    op.execute("ALTER TABLE backups ADD COLUMN fk_snapshot JSON")


def downgrade() -> None:
    op.execute("ALTER TABLE backups DROP COLUMN fk_snapshot")
    op.execute("ALTER TABLE fk_games DROP COLUMN originals")
    op.execute("ALTER TABLE fk_games DROP COLUMN sent_setup")
    op.execute("ALTER TABLE fk_games DROP COLUMN sent_roster")
    op.execute("ALTER TABLE fk_games DROP COLUMN target_teams")
