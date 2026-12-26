"""What each person used of their daily AI allowances (P3-09, ADR 0032).

Revision ID: 0048
Revises: 0047
"""

import sqlalchemy as sa

from alembic import op

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    """Create the ai_usage table. The old counts were only in memory, so there is nothing to copy."""
    op.create_table(
        "ai_usage",
        sa.Column("user_id", BIG_ID, nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("units", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("user_id", "day", "kind", name="pk_ai_usage"),
        sa.CheckConstraint("kind in ('ai_background')", name="kind"),
        sa.CheckConstraint("units >= 0", name="units"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_ai_usage_user_id_users", ondelete="CASCADE"),
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE ai_usage ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop it; everyone's allowance starts anew."""
    op.drop_table("ai_usage")
