"""When an account was suspended and the admin's note on why.

* users.suspended_at: set when an admin suspends the account, cleared when it is reactivated.
* users.suspended_reason: the admin's short note (shown only to admins). Both are nullable, so existing rows
  and older code keep working; nothing is dropped or rewritten.

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the two nullable suspension columns."""
    op.add_column("users", sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("suspended_reason", sa.String(300), nullable=True))


def downgrade() -> None:
    """Drop the two suspension columns."""
    op.drop_column("users", "suspended_reason")
    op.drop_column("users", "suspended_at")
