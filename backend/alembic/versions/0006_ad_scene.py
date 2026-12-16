"""An ad keeps the scene it was drawn from.

* ads.scene: JSON with the words, size, colour set, background, price text and photo key, so the ad can be drawn
  again after an edit.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the scene column to ads."""
    op.add_column("ads", sa.Column("scene", sa.JSON(), nullable=True))


def downgrade() -> None:
    """Remove the scene column from ads."""
    op.drop_column("ads", "scene")
