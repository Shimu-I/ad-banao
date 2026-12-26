"""Copy the old activity log into the audit log (P3-10, ADR 0033).

A line keeps its number, so this can run again. What an old line does not say stays empty: the request, which brand,
product or ad it was about, and the workspace unless the person belongs to only one.

Revision ID: 0050
Revises: 0049
"""

import logging
from collections.abc import Iterator

import sqlalchemy as sa

from alembic import op

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None

BATCH = 1000

# Done to an account by an admin (or from the server settings); in all other lines the account itself acted.
BY_ADMIN = (
    "admin_role_changed",
    "admin_suspended",
    "admin_reactivated",
    "admin_signed_out_user",
    "admin_notified",
    "admin_resolved_report",
)
BACKUPS = ("backup_downloaded", "backup_restored")


def _table(name: str, *columns: str) -> sa.TableClause:
    return sa.table(name, *(sa.column(column) for column in columns))


OLD = _table("activity_events", "id", "user_id", "actor_id", "event_type", "detail", "created_at")
NEW = _table(
    "audit_events",
    "id",
    "occurred_at",
    "actor_user_id",
    "workspace_id",
    "subject_type",
    "subject_public_id",
    "action",
    "metadata",
)
USERS = _table("users", "id", "public_id")
MEMBERS = _table("workspace_members", "workspace_id", "user_id")

log = logging.getLogger("alembic.runtime.migration")

Range = tuple[int, int]


def _batches(connection: sa.Connection, rows: sa.TableClause, wanted: sa.ColumnElement[bool]) -> Iterator[Range]:
    last = 0
    while True:
        batch = sa.select(rows.c.id).where(rows.c.id > last, wanted).order_by(rows.c.id).limit(BATCH)
        ids = connection.execute(batch).scalars().all()
        if not ids:
            return
        yield ids[0], ids[-1]
        last = ids[-1]


def _highest(connection: sa.Connection, table: str) -> int:
    return connection.scalar(sa.select(sa.func.coalesce(sa.func.max(sa.column("id")), 0)).select_from(sa.table(table)))


def _number_on(connection: sa.Connection, table: str) -> None:
    """PostgreSQL does not notice numbers that an INSERT gave itself."""
    if connection.dialect.name == "postgresql":
        connection.execute(
            sa.text("SELECT setval(pg_get_serial_sequence(:table, 'id'), :next, false)"),
            {"table": table, "next": _highest(connection, table) + 1},
        )


def _copied() -> sa.Select[tuple[object, ...]]:
    """The old lines as rows of the new table."""
    action = OLD.c.event_type
    content = sa.or_(
        *(action.startswith(prefix, autoescape=True) for prefix in ("brand_", "product_", "ad_")),
        action == "copy_generated",
    )
    only_workspace = (
        sa.select(sa.func.min(MEMBERS.c.workspace_id))
        .where(MEMBERS.c.user_id == OLD.c.user_id)
        .having(sa.func.count() == 1)
        .scalar_subquery()
    )
    make_json = sa.func.jsonb_build_object if op.get_bind().dialect.name == "postgresql" else sa.func.json_object
    details = sa.case(
        (OLD.c.detail.is_(None), make_json()), else_=make_json(sa.literal_column("'detail'"), OLD.c.detail)
    )
    return sa.select(
        OLD.c.id,
        OLD.c.created_at,
        sa.case((action.in_(BY_ADMIN), OLD.c.actor_id), else_=OLD.c.user_id),
        sa.case((sa.or_(content, action.in_(BACKUPS)), only_workspace)),
        sa.case((sa.and_(sa.not_(content), USERS.c.id.is_not(None)), "user")),
        sa.case((sa.not_(content), USERS.c.public_id)),
        action,
        details,
    ).select_from(OLD.outerjoin(USERS, USERS.c.id == OLD.c.user_id))


def _given_back(top: int) -> sa.Select[tuple[object, ...]]:
    """The new lines as rows of the old table, numbered on from its last one."""
    if op.get_bind().dialect.name == "postgresql":
        detail = sa.func.jsonb_extract_path_text(NEW.c.metadata, "detail")
    else:
        detail = sa.func.json_extract(NEW.c.metadata, "$.detail")
    by_admin, about_user = NEW.c.action.in_(BY_ADMIN), NEW.c.subject_type == "user"
    return sa.select(
        NEW.c.id + top,
        sa.case((about_user, USERS.c.id), (by_admin, sa.null()), else_=NEW.c.actor_user_id),
        sa.case((by_admin, NEW.c.actor_user_id)),
        NEW.c.action,
        detail,
        NEW.c.occurred_at,
    ).select_from(NEW.outerjoin(USERS, sa.and_(about_user, USERS.c.public_id == NEW.c.subject_public_id)))


def upgrade() -> None:
    """Copy every line; the old table stays as it is until P3-11."""
    connection = op.get_bind()
    missing = ~sa.exists().where(NEW.c.id == OLD.c.id)
    for first, last in _batches(connection, OLD, missing):
        rows = _copied().where(OLD.c.id.between(first, last), missing)
        connection.execute(sa.insert(NEW).from_select([column.name for column in NEW.c], rows))
        log.info("audit log: lines %s to %s copied", first, last)
    _number_on(connection, "audit_events")


def downgrade() -> None:
    """Give the old log the lines written since, then empty the new one."""
    connection = op.get_bind()
    top = _highest(connection, "activity_events")
    # The old server may have written lines meanwhile, so an equal number alone does not make a line the same.
    since = ~sa.exists().where(
        OLD.c.id == NEW.c.id,
        OLD.c.id <= top,
        OLD.c.created_at == NEW.c.occurred_at,
        OLD.c.event_type == NEW.c.action,
    )
    for first, last in _batches(connection, NEW, since):
        rows = _given_back(top).where(NEW.c.id.between(first, last), since)
        connection.execute(sa.insert(OLD).from_select([column.name for column in OLD.c], rows))
    _number_on(connection, "activity_events")
    op.execute("DELETE FROM audit_events")
