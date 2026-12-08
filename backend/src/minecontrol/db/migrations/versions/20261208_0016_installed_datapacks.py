"""Datapacks installed from Modrinth (ADR 0034).

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-08

One row per datapack MineControl downloaded and verified; deleted with its
server.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "installed_datapacks",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column("project_id", sa.String(length=64), nullable=False),
        sa.Column("project_name", sa.String(length=200), nullable=False),
        sa.Column("version_id", sa.String(length=100), nullable=False),
        sa.Column("version_name", sa.String(length=100), nullable=False),
        sa.Column("file_name", sa.String(length=255, collation="NOCASE"), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha512", sa.String(length=128), nullable=False),
        sa.Column("installed_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("size_bytes > 0", name=op.f("ck_installed_datapacks_size_positive")),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_installed_datapacks_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_installed_datapacks")),
        sa.UniqueConstraint(
            "file_name", "server_id", name=op.f("uq_installed_datapacks_file_name")
        ),
        sa.UniqueConstraint(
            "project_id", "server_id", name=op.f("uq_installed_datapacks_project_id")
        ),
    )
    op.create_index(op.f("ix_installed_datapacks_server_id"), "installed_datapacks", ["server_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_installed_datapacks_server_id"), table_name="installed_datapacks")
    op.drop_table("installed_datapacks")
