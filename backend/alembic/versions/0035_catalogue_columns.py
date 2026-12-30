"""When a brand or product was archived, the price to compare with, and defaults for the columns they replace (P3-04).

The app stops writing the replaced columns, so the database has to fill them.

Revision ID: 0035
Revises: 0034
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.db.workspace_triggers import create_workspace_triggers, drop_workspace_triggers

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None

JSON_DOCUMENT = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
REPLACED = {
    "brands": {"primary_colors": "[]", "secondary_colors": "[]"},
    "products": {"specs": "{}", "allowed_claims": "[]", "key_features": "[]"},
}


def _defaults(batch: op.batch_alter_table, table: str, *, on: bool) -> None:
    for name, empty in REPLACED[table].items():
        batch.alter_column(
            name, existing_type=JSON_DOCUMENT, existing_nullable=False, server_default=empty if on else None
        )
    batch.alter_column(
        "is_archived",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        server_default=sa.false() if on else None,
    )


def upgrade() -> None:
    """Add the columns; on SQLite this rebuilds the tables, which loses their triggers."""
    drop_workspace_triggers(op.get_bind())
    for table in REPLACED:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("archived_at", sa.DateTime(timezone=True)))
            if table == "products":
                batch.add_column(sa.Column("compare_at_price", sa.Numeric(12, 2)))
            _defaults(batch, table, on=True)
    create_workspace_triggers(op.get_bind())


def downgrade() -> None:
    """Drop them; the downgrade of 0036 put their contents back into the old columns."""
    drop_workspace_triggers(op.get_bind())
    for table in reversed(REPLACED):
        with op.batch_alter_table(table) as batch:
            _defaults(batch, table, on=False)
            if table == "products":
                batch.drop_column("compare_at_price")
            batch.drop_column("archived_at")
    create_workspace_triggers(op.get_bind())
