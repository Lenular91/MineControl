"""Servers, server runs and the event journal.

Datetimes are stored as naive UTC (``minecontrol.db.types.UTCDateTime``);
the migration uses the plain storage type so it never depends on app code.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _enum(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True)


def upgrade() -> None:
    op.create_table(
        "servers",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=64, collation="NOCASE"), nullable=False),
        sa.Column("software", _enum("software", "vanilla", "paper"), nullable=False),
        sa.Column("minecraft_version", sa.String(length=64), nullable=False),
        sa.Column("software_build", sa.Integer(), nullable=True),
        sa.Column("java_major", sa.Integer(), nullable=False),
        sa.Column("memory_min_mb", sa.Integer(), nullable=False),
        sa.Column("memory_max_mb", sa.Integer(), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False),
        sa.Column("max_players", sa.Integer(), nullable=False),
        sa.Column(
            "gamemode",
            _enum("gamemode", "survival", "creative", "adventure", "spectator"),
            nullable=False,
        ),
        sa.Column(
            "difficulty", _enum("difficulty", "peaceful", "easy", "normal", "hard"), nullable=False
        ),
        sa.Column("motd", sa.String(length=150), nullable=False),
        sa.Column("eula_accepted_at", sa.DateTime(), nullable=True),
        sa.Column(
            "install_state",
            _enum("install_state", "pending", "installing", "installed", "failed"),
            nullable=False,
        ),
        sa.Column("msmp_secret", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name=op.f("ck_servers_name_not_blank")),
        sa.CheckConstraint(
            "length(minecraft_version) > 0", name=op.f("ck_servers_version_not_blank")
        ),
        sa.CheckConstraint("port BETWEEN 1024 AND 65535", name=op.f("ck_servers_port_range")),
        sa.CheckConstraint("memory_min_mb >= 512", name=op.f("ck_servers_memory_min")),
        sa.CheckConstraint("memory_max_mb >= memory_min_mb", name=op.f("ck_servers_memory_order")),
        sa.CheckConstraint(
            "max_players BETWEEN 1 AND 1000", name=op.f("ck_servers_max_players_range")
        ),
        sa.CheckConstraint("java_major >= 8", name=op.f("ck_servers_java_major_min")),
        sa.CheckConstraint(
            "software_build IS NULL OR software_build > 0", name=op.f("ck_servers_build_positive")
        ),
        sa.CheckConstraint(
            "msmp_secret IS NULL OR length(msmp_secret) = 40",
            name=op.f("ck_servers_msmp_secret_length"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_servers")),
        sa.UniqueConstraint("name", name=op.f("uq_servers_name")),
        sa.UniqueConstraint("port", name=op.f("uq_servers_port")),
    )

    op.create_table(
        "server_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("stopped_at", sa.DateTime(), nullable=True),
        sa.Column("pid", sa.Integer(), nullable=False),
        sa.Column("process_created_at", sa.Float(), nullable=False),
        sa.Column("exit_code", sa.Integer(), nullable=True),
        sa.Column(
            "stop_reason",
            _enum(
                "stop_reason",
                "requested",
                "backend_shutdown",
                "crashed",
                "killed",
                "orphan_stopped",
                "lost",
            ),
            nullable=True,
        ),
        sa.CheckConstraint(
            "stopped_at IS NULL OR stopped_at >= started_at",
            name=op.f("ck_server_runs_stop_after_start"),
        ),
        sa.CheckConstraint("pid > 0", name=op.f("ck_server_runs_pid_positive")),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_server_runs_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_server_runs")),
    )
    op.create_index(op.f("ix_server_runs_server_id"), "server_runs", ["server_id"])
    op.create_index(
        "uq_server_runs_open",
        "server_runs",
        ["server_id"],
        unique=True,
        sqlite_where=sa.text("stopped_at IS NULL"),
    )

    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("server_id", sa.String(length=32), nullable=True),
        sa.Column("level", _enum("level", "info", "warning", "error"), nullable=False),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_events_server_id_servers"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_events")),
    )
    op.create_index(op.f("ix_events_created_at"), "events", ["created_at"])
    op.create_index(op.f("ix_events_server_id"), "events", ["server_id"])


def downgrade() -> None:
    op.drop_table("events")
    op.drop_table("server_runs")
    op.drop_table("servers")
