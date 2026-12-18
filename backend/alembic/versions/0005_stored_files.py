"""Photos kept in the database.

* stored_files: one row per uploaded file (key, content type, bytes). Used when STORAGE_BACKEND=database.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the table that holds uploaded files in the database."""
    op.create_table(
        "stored_files",
        sa.Column("key", sa.String(500), primary_key=True),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    """Drop the stored files table."""
    op.drop_table("stored_files")
