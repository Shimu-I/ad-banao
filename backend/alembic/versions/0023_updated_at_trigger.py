"""PostgreSQL advances updated_at on every UPDATE that does not set it (P3-01).

A later data migration that must not count as a change has to switch the trigger off for its own run.

Revision ID: 0023
Revises: 0022
"""

from alembic import op
from app.db.conventions import (
    CREATE_UPDATED_AT_FUNCTION,
    DROP_UPDATED_AT_FUNCTION,
    create_updated_at_trigger,
    drop_updated_at_trigger,
)

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None

TABLES = ("users", "brands", "products", "ads")


def upgrade() -> None:
    """Create the function and one trigger per table."""
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute(CREATE_UPDATED_AT_FUNCTION)
    for table in TABLES:
        op.execute(create_updated_at_trigger(table))


def downgrade() -> None:
    """Drop the triggers and the function."""
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in TABLES:
        op.execute(drop_updated_at_trigger(table))
    op.execute(DROP_UPDATED_AT_FUNCTION)
