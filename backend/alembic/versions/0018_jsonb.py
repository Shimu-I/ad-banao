"""JSON columns become JSONB on PostgreSQL (P3-01).

JSONB does not keep the order of an object's keys, so the downgrade gives back equal documents, not equal text.

Revision ID: 0018
Revises: 0017
"""

from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None

JSON_COLUMNS = {
    "brands": ["primary_colors", "secondary_colors", "fonts"],
    "products": ["specs", "allowed_claims", "key_features"],
    "ads": ["scene"],
    "verification_checks": ["evidence"],
    "jobs": ["payload", "result", "error"],
}


def _change_type(new_type: str) -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for table, columns in JSON_COLUMNS.items():
        changes = (f"ALTER COLUMN {column} TYPE {new_type} USING {column}::{new_type}" for column in columns)
        op.execute(f"ALTER TABLE {table} " + ", ".join(changes))


def upgrade() -> None:
    """Convert the columns to jsonb."""
    _change_type("jsonb")


def downgrade() -> None:
    """Convert the columns back to json."""
    _change_type("json")
