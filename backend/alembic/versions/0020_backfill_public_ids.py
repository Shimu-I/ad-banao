"""Public ids, step 2 of 3: give one to every row that has none (P3-01).

Runs in batches and only touches rows without an id, so it can be repeated.

Revision ID: 0020
Revises: 0019
"""

import logging

import sqlalchemy as sa

from alembic import op
from app.domain.ids import uuid7

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None

TABLES = ("users", "brands", "products", "ads")
BATCH = 1000

log = logging.getLogger("alembic.runtime.migration")


def _fill(connection: sa.Connection, name: str) -> int:
    table = sa.table(name, sa.column("id", sa.BigInteger()), sa.column("public_id", sa.Uuid()))
    missing = sa.select(table.c.id).where(table.c.public_id.is_(None)).order_by(table.c.id).limit(BATCH)
    change = table.update().where(table.c.id == sa.bindparam("row_id")).values(public_id=sa.bindparam("new_id"))
    done = 0
    while ids := connection.execute(missing).scalars().all():
        connection.execute(change, [{"row_id": row_id, "new_id": uuid7()} for row_id in ids])
        done += len(ids)
    return done


def upgrade() -> None:
    """Fill the empty public ids, table by table."""
    for name in TABLES:
        log.info("public ids: %s rows of %s filled", _fill(op.get_bind(), name), name)


def downgrade() -> None:
    """Keep the ids: 0019 drops the column."""
