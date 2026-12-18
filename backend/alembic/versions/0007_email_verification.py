"""Confirming an email address with a code.

Everyone who signed up before this counts as confirmed (we cannot ask them retroactively without locking them out).

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the email verification columns to users."""
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("email_code_hash", sa.String(64), nullable=True))
    op.add_column("users", sa.Column("email_code_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("email_code_sent_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("email_code_tries", sa.Integer(), nullable=False, server_default="0"))
    op.execute("UPDATE users SET email_verified_at = created_at")


def downgrade() -> None:
    """Remove the email verification columns from users."""
    for name in (
        "email_code_tries",
        "email_code_sent_at",
        "email_code_expires_at",
        "email_code_hash",
        "email_verified_at",
    ):
        op.drop_column("users", name)
