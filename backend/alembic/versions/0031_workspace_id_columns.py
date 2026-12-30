"""Brands, products and ads can name their workspace; empty until 0032 fills it (P3-03).

Revision ID: 0031
Revises: 0030
"""

import sqlalchemy as sa

from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
TABLES = ("brands", "products", "ads")


def upgrade() -> None:
    """Add the empty columns."""
    for table in TABLES:
        op.add_column(table, sa.Column("workspace_id", BIG_ID, nullable=True))


def downgrade() -> None:
    """Drop them; who owns what is still known from brands.user_id."""
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.drop_column("workspace_id")
