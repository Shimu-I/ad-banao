"""Public ids, step 1 of 3: an empty column that new rows fill (P3-01).

The database default covers code that does not know the column yet.

Revision ID: 0019
Revises: 0018
"""

import sqlalchemy as sa

from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None

TABLES = ("users", "brands", "products", "ads")


def _random_uuid() -> sa.TextClause:
    sqlite = op.get_bind().dialect.name == "sqlite"
    return sa.text("(lower(hex(randomblob(16))))" if sqlite else "gen_random_uuid()")


def upgrade() -> None:
    """Add the column without a value for the rows that exist, then the default for new ones."""
    for table in TABLES:
        op.add_column(table, sa.Column("public_id", sa.Uuid(), nullable=True))
        with op.batch_alter_table(table) as batch:
            batch.alter_column("public_id", existing_type=sa.Uuid(), server_default=_random_uuid())


def downgrade() -> None:
    """Drop the column; the ids are lost."""
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.drop_column("public_id")
