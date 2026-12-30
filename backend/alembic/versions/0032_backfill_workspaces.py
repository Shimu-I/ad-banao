"""One workspace per account, owned by it, and everything it made goes there (P3-03).

Works through the accounts in batches and skips what is already done, so it can run again.

Revision ID: 0032
Revises: 0031
"""

import logging
from collections.abc import Iterator

import sqlalchemy as sa

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None

BATCH = 1000
TABLES = ("brands", "products", "ads")

log = logging.getLogger("alembic.runtime.migration")

SLUG = {"postgresql": "left(replace(gen_random_uuid()::text, '-', ''), 12)", "sqlite": "lower(hex(randomblob(6)))"}
STATEMENTS = (
    """INSERT INTO workspaces (name, slug, phone, default_locale, created_by, created_at, updated_at)
    SELECT coalesce(nullif(business_name, ''), display_name), {slug}, phone, language, id, created_at, created_at
    FROM users WHERE id BETWEEN :first AND :last AND NOT EXISTS
        (SELECT 1 FROM workspace_members m WHERE m.user_id = users.id AND m.role = 'owner') ORDER BY id""",
    """INSERT INTO workspace_members (workspace_id, user_id, role, joined_at)
    SELECT id, created_by, 'owner', created_at FROM workspaces
    WHERE created_by BETWEEN :first AND :last AND NOT EXISTS
        (SELECT 1 FROM workspace_members m WHERE m.user_id = workspaces.created_by AND m.role = 'owner')""",
    """UPDATE brands SET workspace_id = (SELECT min(m.workspace_id) FROM workspace_members m
        WHERE m.user_id = brands.user_id AND m.role = 'owner')
    WHERE workspace_id IS NULL AND user_id BETWEEN :first AND :last""",
    """UPDATE products SET workspace_id = (SELECT b.workspace_id FROM brands b WHERE b.id = products.brand_id)
    WHERE workspace_id IS NULL
    AND brand_id IN (SELECT id FROM brands WHERE user_id BETWEEN :first AND :last)""",
    """UPDATE ads SET workspace_id = (SELECT p.workspace_id FROM products p WHERE p.id = ads.product_id)
    WHERE workspace_id IS NULL AND product_id IN (SELECT p.id FROM products p JOIN brands b ON b.id = p.brand_id
        WHERE b.user_id BETWEEN :first AND :last)""",
)


def _updated_at_triggers(connection: sa.Connection, state: str) -> None:
    """Naming the workspace is not a change of the row, so updated_at must stay."""
    if connection.dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} {state} TRIGGER trg_{table}_set_updated_at")


def _batches(connection: sa.Connection) -> Iterator[dict[str, int]]:
    accounts = sa.text("SELECT id FROM users WHERE id > :last ORDER BY id LIMIT :size")
    last = 0
    while ids := connection.scalars(accounts, {"last": last, "size": BATCH}).all():
        yield {"first": ids[0], "last": ids[-1]}
        last = ids[-1]


def upgrade() -> None:
    """Open the workspaces and fill the columns."""
    connection = op.get_bind()
    slug = SLUG[connection.dialect.name]
    _updated_at_triggers(connection, "DISABLE")
    for batch in _batches(connection):
        for statement in STATEMENTS:
            connection.execute(sa.text(statement.replace("{slug}", slug)), batch)
        log.info("workspaces: accounts %s to %s done", batch["first"], batch["last"])
    _updated_at_triggers(connection, "ENABLE")


def downgrade() -> None:
    """Nothing to take back: 0031 and 0030 drop the columns and tables, and brands.user_id was never changed."""
