"""The library of ready backgrounds that the nightly job fills (P5-14, ADR 0053).

A downgrade forgets what the pictures suit. Their files stay, because ads may show them.

Revision ID: 0059
Revises: 0058
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0059"
down_revision = "0058"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
JSON_DOCUMENT = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    """Create the table; the pictures that came with the app are not in it."""
    op.create_table(
        "library_backgrounds",
        sa.Column("file_id", BIG_ID, nullable=False),
        sa.Column("look", sa.String(40), nullable=True),
        sa.Column("occasion", sa.String(40), nullable=True),
        sa.Column("dark", sa.Boolean(), nullable=False),
        sa.Column("families", JSON_DOCUMENT, nullable=False),
        sa.Column("tags", JSON_DOCUMENT, nullable=False),
        sa.Column("fingerprint", sa.String(32), nullable=False),
        sa.PrimaryKeyConstraint("file_id", name="pk_library_backgrounds"),
        sa.CheckConstraint("(look IS NULL) <> (occasion IS NULL)", name="theme"),
        sa.ForeignKeyConstraint(
            ["file_id"], ["files.id"], name="fk_library_backgrounds_file_id_files", ondelete="CASCADE"
        ),
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE library_backgrounds ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop it."""
    op.drop_table("library_backgrounds")
