"""A profile photo for each user.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the profile photo path to users."""
    op.add_column("users", sa.Column("avatar_path", sa.String(300), nullable=True))


def downgrade() -> None:
    """Remove the profile photo path from users."""
    op.drop_column("users", "avatar_path")
