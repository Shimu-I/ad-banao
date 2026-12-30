"""How many calls each AI provider got per day, for the whole site (P5-08, ADR 0048).

Revision ID: 0056
Revises: 0055
"""

import sqlalchemy as sa

from alembic import op

revision = "0056"
down_revision = "0055"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the ai_provider_usage table. The old counts were only in memory, so there is nothing to copy."""
    op.create_table(
        "ai_provider_usage",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("calls", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("day", "provider", name="pk_ai_provider_usage"),
        sa.CheckConstraint("calls >= 0", name="calls"),
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE ai_provider_usage ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop it; every provider's budget starts anew."""
    op.drop_table("ai_provider_usage")
