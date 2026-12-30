"""Ids are 64-bit on PostgreSQL (P3-01). SQLite integers already are.

Changing the type rewrites a table and locks it meanwhile, so each table is rewritten once.

Revision ID: 0017
Revises: 0016
"""

import sqlalchemy as sa

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

ID_COLUMNS = {
    "users": ["id"],
    "user_sessions": ["id", "user_id"],
    "one_time_codes": ["id", "user_id"],
    "pending_signups": ["id"],
    "activity_events": ["id", "user_id", "actor_id"],
    "brands": ["id", "user_id"],
    "products": ["id", "brand_id"],
    "ads": ["id", "product_id"],
    "verification_reports": ["id", "ad_id"],
    "verification_checks": ["id", "report_id"],
    "notifications": ["id", "user_id"],
    "issue_reports": ["id", "user_id"],
    "jobs": ["id", "user_id"],
}


def _change_type(new_type: str) -> None:
    connection = op.get_bind()
    if connection.dialect.name != "postgresql":
        return
    for table, columns in ID_COLUMNS.items():
        op.execute(f"ALTER TABLE {table} " + ", ".join(f"ALTER COLUMN {column} TYPE {new_type}" for column in columns))
        sequence = connection.execute(sa.text("SELECT pg_get_serial_sequence(:table, 'id')"), {"table": table}).scalar()
        op.execute(f"ALTER SEQUENCE {sequence} AS {new_type}")


def upgrade() -> None:
    """Make ids, the columns that point at them and their sequences bigint."""
    _change_type("bigint")


def downgrade() -> None:
    """Make them integer again; PostgreSQL refuses when an id no longer fits."""
    _change_type("integer")
