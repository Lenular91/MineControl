"""The settings of the diagnosis of a server, and its slowdowns (ADR 0104)."""

from collections.abc import Sequence

from alembic import op

revision: str = "0034"
down_revision: str | None = "0033"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE vitals_settings (
            server_id VARCHAR(32) NOT NULL,
            level VARCHAR(16) NOT NULL,
            interval_seconds INTEGER NOT NULL,
            slow_tps FLOAT NOT NULL,
            slow_tick_ms INTEGER NOT NULL,
            CONSTRAINT pk_vitals_settings PRIMARY KEY (server_id),
            CONSTRAINT fk_vitals_settings_server_id_servers
                FOREIGN KEY(server_id) REFERENCES servers (id) ON DELETE CASCADE,
            CONSTRAINT ck_vitals_settings_vitals_level
                CHECK (level IN ('off', 'essential', 'advanced')),
            CONSTRAINT ck_vitals_settings_interval_allowed
                CHECK (interval_seconds IN (5, 10, 30, 60)),
            CONSTRAINT ck_vitals_settings_slow_tps_range
                CHECK (slow_tps BETWEEN 1 AND 19.5),
            CONSTRAINT ck_vitals_settings_slow_tick_range
                CHECK (slow_tick_ms BETWEEN 100 AND 10000)
        )
        """
    )
    op.execute(
        """
        CREATE TABLE server_slowdowns (
            id INTEGER NOT NULL,
            server_id VARCHAR(32) NOT NULL,
            started_at DATETIME NOT NULL,
            ended_at DATETIME NOT NULL,
            lowest_tps FLOAT,
            longest_tick_ms FLOAT,
            gc_ms FLOAT,
            players INTEGER,
            during JSON NOT NULL,
            CONSTRAINT pk_server_slowdowns PRIMARY KEY (id),
            CONSTRAINT fk_server_slowdowns_server_id_servers
                FOREIGN KEY(server_id) REFERENCES servers (id) ON DELETE CASCADE
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_server_slowdowns_server_id ON server_slowdowns (server_id, started_at)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE server_slowdowns")
    op.execute("DROP TABLE vitals_settings")
