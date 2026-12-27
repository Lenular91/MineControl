"""The Discord channel a server writes in (ADR 0075)."""

from collections.abc import Sequence

from alembic import op

revision: str = "0030"
down_revision: str | None = "0029"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE discord_webhooks (
            server_id VARCHAR(32) NOT NULL,
            webhook_id VARCHAR(20) NOT NULL,
            token VARCHAR(100) NOT NULL,
            name VARCHAR(80) NOT NULL,
            post_state BOOLEAN DEFAULT 0 NOT NULL,
            post_results BOOLEAN DEFAULT 0 NOT NULL,
            state_message_id VARCHAR(20),
            results_message_id VARCHAR(20),
            results_first_round INTEGER,
            results_last_round INTEGER DEFAULT 0 NOT NULL,
            evening_started_at DATETIME,
            CONSTRAINT pk_discord_webhooks PRIMARY KEY (server_id),
            CONSTRAINT fk_discord_webhooks_server_id_servers
                FOREIGN KEY(server_id) REFERENCES servers (id) ON DELETE CASCADE
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE discord_webhooks")
