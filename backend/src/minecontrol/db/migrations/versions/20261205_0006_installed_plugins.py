"""Plugins installed from a catalogue.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "installed_plugins",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("server_id", sa.String(length=32), nullable=False),
        sa.Column(
            "source",
            sa.Enum("modrinth", "hangar", name="source", native_enum=False, create_constraint=True),
            nullable=False,
        ),
        sa.Column("project_id", sa.String(length=64), nullable=False),
        sa.Column("project_name", sa.String(length=200), nullable=False),
        sa.Column("version_id", sa.String(length=100), nullable=False),
        sa.Column("version_name", sa.String(length=100), nullable=False),
        sa.Column("file_name", sa.String(length=255, collation="NOCASE"), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("algorithm", sa.String(length=10), nullable=False),
        sa.Column("digest", sa.String(length=128), nullable=False),
        sa.Column("installed_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "algorithm IN ('sha256', 'sha512')",
            name=op.f("ck_installed_plugins_algorithm_known"),
        ),
        sa.CheckConstraint("size_bytes > 0", name=op.f("ck_installed_plugins_size_positive")),
        sa.ForeignKeyConstraint(
            ["server_id"],
            ["servers.id"],
            name=op.f("fk_installed_plugins_server_id_servers"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_installed_plugins")),
        sa.UniqueConstraint("file_name", "server_id", name=op.f("uq_installed_plugins_file_name")),
        sa.UniqueConstraint(
            "project_id", "source", "server_id", name=op.f("uq_installed_plugins_project_id")
        ),
    )
    with op.batch_alter_table("installed_plugins", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_installed_plugins_server_id"), ["server_id"], unique=False
        )


def downgrade() -> None:
    with op.batch_alter_table("installed_plugins", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_installed_plugins_server_id"))
    op.drop_table("installed_plugins")
