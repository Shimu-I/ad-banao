"""No second active brand or product with one name, no impossible prices, no unknown currencies (P3-04, ADR 0027).

On SQLite the unique indexes come last: rebuilding a table there loses an index on an expression.

Revision ID: 0037
Revises: 0036
"""

import sqlalchemy as sa

from alembic import op
from app.db.workspace_triggers import create_workspace_triggers, drop_workspace_triggers

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None

ACTIVE = sa.text("archived_at IS NULL")
UNIQUE_NAMES = (
    ("ix_brands_workspace_id_lower_name", "brands", "workspace_id"),
    ("ix_products_brand_id_lower_name", "products", "brand_id"),
)


def upgrade() -> None:
    """Add the checks, the link to the currencies and the unique indexes."""
    drop_workspace_triggers(op.get_bind())
    with op.batch_alter_table("products") as batch:
        batch.create_check_constraint("price", "price >= 0")
        batch.create_check_constraint("compare_at_price", "compare_at_price IS NULL OR compare_at_price > price")
        batch.create_foreign_key(
            "fk_products_currency_currencies", "currencies", ["currency"], ["code"], ondelete="RESTRICT"
        )
    create_workspace_triggers(op.get_bind())
    for name, table, home in UNIQUE_NAMES:
        op.create_index(
            name, table, [home, sa.text("lower(name)")], unique=True, postgresql_where=ACTIVE, sqlite_where=ACTIVE
        )


def downgrade() -> None:
    """Remove them again."""
    for name, table, _ in UNIQUE_NAMES:
        op.drop_index(name, table_name=table)
    drop_workspace_triggers(op.get_bind())
    with op.batch_alter_table("products") as batch:
        batch.drop_constraint("fk_products_currency_currencies", type_="foreignkey")
        batch.drop_constraint("compare_at_price", type_="check")
        batch.drop_constraint("price", type_="check")
    create_workspace_triggers(op.get_bind())
