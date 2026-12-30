"""Drop the account columns that the tables of P3-02 and P3-05 replaced (P3-11, ADR 0037).

Not to be undone: a downgrade makes the columns again, empty. The downgrades of 0040 and 0029 then fill them from the
new tables; what only the old columns held comes back from a backup (docs/07-operations.md).

Revision ID: 0051
Revises: 0050
"""

import sqlalchemy as sa

from alembic import op

revision = "0051"
down_revision = "0050"
branch_labels = None
depends_on = None

MOMENT = sa.DateTime(timezone=True)

LEFT_BEHIND = """SELECT count(*) FROM users WHERE password_hash IS NOT NULL
    AND NOT EXISTS (SELECT 1 FROM user_credentials c WHERE c.user_id = users.id)"""

USERS = (
    "password_hash",
    "admin_secret_hash",
    "role",
    "is_active",
    "avatar_path",
    "email_code_hash",
    "email_code_expires_at",
    "email_code_sent_at",
    "email_code_tries",
)


def upgrade() -> None:
    """Drop them, unless an account would lose its password.

    Raises:
        RuntimeError: Some accounts have a password in the old column only.
    """
    if left := op.get_bind().scalar(sa.text(LEFT_BEHIND)):
        raise RuntimeError(f"{left} accounts have a password only in users.password_hash; nothing was dropped.")
    for name in USERS:
        op.drop_column("users", name)
    op.drop_column("user_sessions", "admin_verified")
    op.drop_column("one_time_codes", "used_at")
    op.drop_column("one_time_codes", "created_at")


def downgrade() -> None:
    """Make them again with their defaults; the code of 0050 reads none of them."""
    recreate = "always" if op.get_bind().dialect.name == "sqlite" else "never"  # SQLite cannot add this default
    with op.batch_alter_table("one_time_codes", recreate=recreate) as batch:
        batch.add_column(sa.Column("used_at", MOMENT, nullable=True))
        batch.add_column(sa.Column("created_at", MOMENT, nullable=False, server_default=sa.func.now()))
    op.add_column("user_sessions", sa.Column("admin_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
    for column in (
        sa.Column("password_hash", sa.String(300)),
        sa.Column("admin_secret_hash", sa.String(300)),
        sa.Column("role", sa.String(10), nullable=False, server_default="user"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("avatar_path", sa.String(300)),
        sa.Column("email_code_hash", sa.String(64)),
        sa.Column("email_code_expires_at", MOMENT),
        sa.Column("email_code_sent_at", MOMENT),
        sa.Column("email_code_tries", sa.Integer(), nullable=False, server_default="0"),
    ):
        op.add_column("users", column)
