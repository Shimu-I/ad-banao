"""What a brand stands for, how its ads look, its font pair, and how buyers reach it (P5-06, ADR 0046).

Traits and word rules have had their tables since 0034. A downgrade loses what these columns hold.

Revision ID: 0054
Revises: 0053
"""

from collections.abc import Iterator
from contextlib import contextmanager

import sqlalchemy as sa
from alembic.operations import BatchOperations

from alembic import op

revision = "0054"
down_revision = "0053"
branch_labels = None
depends_on = None

ACTIVE = sa.text("archived_at IS NULL")
UNIQUE_NAME = "ix_brands_workspace_id_lower_name"
COLUMNS = {
    "vision": 300,
    "style_text": 500,
    "type_pair": 40,
    "whatsapp": 16,
    "page_name": 100,
    "delivery_area": 200,
}
WHATSAPP_NUMBER = (
    "length(whatsapp) BETWEEN 9 AND 16 AND substr(whatsapp, 1, 1) = '+' AND substr(whatsapp, 2, 1) <> '0' "
    "AND ltrim(substr(whatsapp, 2), '0123456789') = ''"
)


@contextmanager
def _changed_brands() -> Iterator[BatchOperations]:
    """SQLite rebuilds the table and loses an index on an expression; PostgreSQL only alters it and keeps the index."""
    rebuilds = op.get_bind().dialect.name == "sqlite"
    if rebuilds:
        op.drop_index(UNIQUE_NAME, table_name="brands")
    with op.batch_alter_table("brands") as batch:
        yield batch
    if rebuilds:
        columns = ["workspace_id", sa.text("lower(name)")]
        op.create_index(UNIQUE_NAME, "brands", columns, unique=True, sqlite_where=ACTIVE)


def upgrade() -> None:
    """Add the columns, all empty."""
    with _changed_brands() as batch:
        for name, length in COLUMNS.items():
            batch.add_column(sa.Column(name, sa.String(length)))
        batch.create_check_constraint("whatsapp", WHATSAPP_NUMBER)


def downgrade() -> None:
    """Drop them."""
    with _changed_brands() as batch:
        batch.drop_constraint("whatsapp", type_="check")
        for name in reversed(COLUMNS):
            batch.drop_column(name)
