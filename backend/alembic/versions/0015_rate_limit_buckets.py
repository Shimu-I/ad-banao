"""Rate limit buckets: how often an address or account used a route in a fixed window (P2-09).

Revision ID: 0015
Revises: 0014
"""

import sqlalchemy as sa

from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the rate_limit_buckets table."""
    op.create_table(
        "rate_limit_buckets",
        sa.Column("bucket", sa.String(120), primary_key=True),
        sa.Column("window_start", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("count", sa.Integer(), nullable=False),
    )
    op.create_index("ix_rate_limit_buckets_window_start", "rate_limit_buckets", ["window_start"])
    # The hosted database keeps row-level security on, like the other tables.
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE rate_limit_buckets ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop the rate_limit_buckets table."""
    op.drop_index("ix_rate_limit_buckets_window_start", table_name="rate_limit_buckets")
    op.drop_table("rate_limit_buckets")
