"""The journal of the updates of the minigames servers (ADR 0103)."""

from collections.abc import Sequence

from alembic import op

revision: str = "0033"
down_revision: str | None = "0032"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE minigames_updates (
            id VARCHAR(36) NOT NULL,
            server_id VARCHAR(32) NOT NULL,
            started_at DATETIME NOT NULL,
            ended_at DATETIME NOT NULL,
            from_revision INTEGER NOT NULL,
            to_revision INTEGER NOT NULL,
            outcome VARCHAR(16) NOT NULL,
            files INTEGER NOT NULL,
            error_code VARCHAR(64),
            CONSTRAINT pk_minigames_updates PRIMARY KEY (id),
            CONSTRAINT fk_minigames_updates_server_id_servers
                FOREIGN KEY(server_id) REFERENCES servers (id) ON DELETE CASCADE,
            CONSTRAINT ck_minigames_updates_update_outcome
                CHECK (outcome IN ('done', 'undone', 'recovered_done', 'recovered_undone'))
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_minigames_updates_server_id ON minigames_updates (server_id, started_at)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE minigames_updates")
