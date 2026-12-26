"""Workspaces and their members (P3-03, ADR 0010).

Revision ID: 0030
Revises: 0029
"""

import sqlalchemy as sa

from alembic import op
from app.db.conventions import RandomUuid, create_updated_at_trigger

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def _moment(name: str) -> sa.Column[sa.DateTime]:
    return sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    """Create both tables, empty."""
    op.create_table(
        "workspaces",
        sa.Column("id", BIG_ID, primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(60), nullable=False, unique=True),
        sa.Column("phone", sa.String(30)),
        sa.Column("default_locale", sa.String(5), nullable=False, server_default="en"),
        sa.Column("created_by", BIG_ID, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("public_id", sa.Uuid(), nullable=False, server_default=RandomUuid()),
        _moment("created_at"),
        _moment("updated_at"),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_workspaces_public_id", "workspaces", ["public_id"], unique=True)
    op.create_index("ix_workspaces_created_by", "workspaces", ["created_by"])
    op.create_table(
        "workspace_members",
        sa.Column("workspace_id", BIG_ID, sa.ForeignKey("workspaces.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", BIG_ID, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role", sa.String(10), nullable=False),
        _moment("joined_at"),
        sa.CheckConstraint("role in ('owner', 'editor', 'viewer')", name="role"),
    )
    op.create_index("ix_workspace_members_user_id", "workspace_members", ["user_id"])
    # The hosted database keeps row-level security on, like the other tables.
    if op.get_bind().dialect.name == "postgresql":
        op.execute(create_updated_at_trigger("workspaces"))
        op.execute("ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE workspace_members ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop both tables."""
    op.drop_table("workspace_members")
    op.drop_table("workspaces")
