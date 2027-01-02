"""The code and values of the site's own notifications, so that the bell can say them in Bangla (P6-09, ADR 0063).

What an admin wrote has none, and neither have notifications from before; they stay as they were written.

Revision ID: 0068
Revises: 0067
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0068"
down_revision = "0067"
branch_labels = None
depends_on = None

COLUMNS = ("title_words", "body_words")


def upgrade() -> None:
    """Add the two columns, empty."""
    kind = sa.JSON(none_as_null=True).with_variant(postgresql.JSONB(none_as_null=True), "postgresql")
    for name in COLUMNS:
        op.add_column("notifications", sa.Column(name, kind, nullable=True))


def downgrade() -> None:
    """Remove them; the English texts are kept."""
    with op.batch_alter_table("notifications") as table:
        for name in COLUMNS:
            table.drop_column(name)
