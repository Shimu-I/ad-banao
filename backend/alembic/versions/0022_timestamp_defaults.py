"""created_at and updated_at get a default in the database (P3-01).

Revision ID: 0022
Revises: 0021
"""

import sqlalchemy as sa

from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None

TABLES = ("users", "brands", "products", "ads")


def _set_default(default: sa.sql.functions.FunctionElement | None) -> None:
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            for column in ("created_at", "updated_at"):
                batch.alter_column(column, existing_type=sa.DateTime(timezone=True), server_default=default)


def upgrade() -> None:
    """Use the current time when an INSERT gives none."""
    _set_default(sa.func.now())


def downgrade() -> None:
    """Remove the defaults."""
    _set_default(None)
