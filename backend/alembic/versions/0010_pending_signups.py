"""Sign-ups that wait for their emailed code: no account exists until the right code is typed.

* pending_signups: one row per sign-up attempt, with hashed token, password and code. Rows are removed when the
  account is created or a day after they were made. Nothing in users changes: accounts made before this keep
  confirming their address the old way (the "Confirm your email" box after sign-in).

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the pending sign-ups table."""
    op.create_table(
        "pending_signups",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(300), nullable=False),
        sa.Column("display_name", sa.String(100), nullable=False),
        sa.Column("business_name", sa.String(200), nullable=True),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("code_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("code_sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sends", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_pending_signups_email", "pending_signups", ["email"])


def downgrade() -> None:
    """Drop the pending sign-ups table."""
    op.drop_index("ix_pending_signups_email", table_name="pending_signups")
    op.drop_table("pending_signups")
