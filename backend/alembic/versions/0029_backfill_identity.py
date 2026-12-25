"""Copy passwords, secret words, roles, status, sessions and email codes to their new places (P3-02).

Works through the accounts in batches. The old columns stay as they are until P3-11 drops them, but the app no longer
writes them, so the downgrade copies the current values back first. Typed codes work for 10 minutes only and are not
copied back: the person asks for a new one.

Revision ID: 0029
Revises: 0028
"""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

import sqlalchemy as sa

from alembic import op
from app.domain.email_policy import canonical_email

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None

BATCH = 1000

log = logging.getLogger("alembic.runtime.migration")

FORWARD = (
    """INSERT INTO user_credentials (user_id, password_hash, changed_at)
    SELECT id, password_hash, created_at FROM users WHERE id BETWEEN :first AND :last AND password_hash IS NOT NULL
    AND NOT EXISTS (SELECT 1 FROM user_credentials c WHERE c.user_id = users.id)""",
    """INSERT INTO admin_factors (user_id, kind, secret_hash, created_at)
    SELECT id, 'secret_word', admin_secret_hash, created_at FROM users
    WHERE id BETWEEN :first AND :last AND admin_secret_hash IS NOT NULL
    AND NOT EXISTS (SELECT 1 FROM admin_factors f WHERE f.user_id = users.id)""",
    """UPDATE users SET platform_role = role, status = CASE WHEN is_active THEN 'active' ELSE 'suspended' END
    WHERE id BETWEEN :first AND :last""",
    """UPDATE user_sessions SET admin_verified_at = CASE WHEN admin_verified THEN created_at END
    WHERE user_id BETWEEN :first AND :last""",
    # Every code was emailed together with a link, in one row at the same moment.
    """UPDATE one_time_codes SET sent_at = created_at, consumed_at = used_at,
    code_hash = (SELECT u.email_code_hash FROM users u WHERE u.id = one_time_codes.user_id
        AND u.email_code_sent_at = one_time_codes.created_at AND one_time_codes.purpose = 'email_verify'),
    attempts = COALESCE((SELECT u.email_code_tries FROM users u WHERE u.id = one_time_codes.user_id
        AND u.email_code_sent_at = one_time_codes.created_at AND one_time_codes.purpose = 'email_verify'), attempts)
    WHERE user_id BETWEEN :first AND :last""",
)
BACK = (
    """UPDATE users SET role = platform_role, is_active = (status = 'active'),
    password_hash = (SELECT c.password_hash FROM user_credentials c WHERE c.user_id = users.id),
    admin_secret_hash = (SELECT f.secret_hash FROM admin_factors f
        WHERE f.user_id = users.id AND f.kind = 'secret_word')
    WHERE id BETWEEN :first AND :last""",
    """UPDATE user_sessions SET admin_verified = (admin_verified_at IS NOT NULL)
    WHERE user_id BETWEEN :first AND :last""",
    """UPDATE one_time_codes SET created_at = sent_at, used_at = consumed_at
    WHERE user_id BETWEEN :first AND :last""",
)


@contextmanager
def _without_updated_at(connection: sa.Connection) -> Iterator[None]:
    """Moving values is not a change of the account, so users.updated_at must stay."""
    postgresql = connection.dialect.name == "postgresql"
    if postgresql:
        op.execute("ALTER TABLE users DISABLE TRIGGER trg_users_set_updated_at")
    yield
    if postgresql:
        op.execute("ALTER TABLE users ENABLE TRIGGER trg_users_set_updated_at")


def _batches(connection: sa.Connection) -> Iterator[list[tuple[int, str]]]:
    last = 0
    accounts = sa.text("SELECT id, email FROM users WHERE id > :last ORDER BY id LIMIT :size")
    while rows := connection.execute(accounts, {"last": last, "size": BATCH}).all():
        yield [(row.id, row.email) for row in rows]
        last = rows[-1].id


def _copy(statements: tuple[str, ...], connection: sa.Connection, accounts: list[tuple[int, str]]) -> None:
    for statement in statements:
        connection.execute(sa.text(statement), {"first": accounts[0][0], "last": accounts[-1][0]})
    log.info("identity: accounts %s to %s copied", accounts[0][0], accounts[-1][0])


def upgrade() -> None:
    """Copy every account, and give the oldest account of each mailbox its canonical email."""
    connection = op.get_bind()
    taken = set(connection.scalars(sa.text("SELECT canonical_email FROM users WHERE canonical_email IS NOT NULL")))
    set_canonical = sa.text("UPDATE users SET canonical_email = :canonical WHERE id = :id AND canonical_email IS NULL")
    with _without_updated_at(connection):
        for accounts in _batches(connection):
            _copy(FORWARD, connection, accounts)
            found = []
            for user_id, email in accounts:
                canonical = canonical_email(email)
                if canonical not in taken:
                    taken.add(canonical)
                    found.append({"id": user_id, "canonical": canonical})
            if found:
                connection.execute(set_canonical, found)


def downgrade() -> None:
    """Copy the current values back to the old columns."""
    connection = op.get_bind()
    with _without_updated_at(connection):
        for accounts in _batches(connection):
            _copy(BACK, connection, accounts)
