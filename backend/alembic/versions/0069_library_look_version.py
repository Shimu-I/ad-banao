"""Which questions an AI answered about a picture of the library of backgrounds (P6-11, ADR 0064).

Pictures from before were only asked about writing. They are not used until the nightly job has looked at them again. A
downgrade forgets the answers and takes no picture out.

Revision ID: 0069
Revises: 0068
"""

import sqlalchemy as sa

from alembic import op

revision = "0069"
down_revision = "0068"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the column; the pictures that are there get 1, the first questions."""
    op.add_column("library_backgrounds", sa.Column("look_version", sa.Integer(), nullable=False, server_default="1"))


def downgrade() -> None:
    """Remove it."""
    with op.batch_alter_table("library_backgrounds") as table:
        table.drop_column("look_version")
