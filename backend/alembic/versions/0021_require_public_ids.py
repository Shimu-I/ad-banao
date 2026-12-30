"""Public ids, step 3 of 3: required and unique (P3-01).

Revision ID: 0021
Revises: 0020
"""

import sqlalchemy as sa

from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None

TABLES = ("users", "brands", "products", "ads")


def upgrade() -> None:
    """Refuse empty and repeated public ids."""
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.alter_column("public_id", existing_type=sa.Uuid(), nullable=False)
            batch.create_index(f"ix_{table}_public_id", ["public_id"], unique=True)


def downgrade() -> None:
    """Allow them again."""
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.drop_index(f"ix_{table}_public_id")
            batch.alter_column("public_id", existing_type=sa.Uuid(), nullable=True)
