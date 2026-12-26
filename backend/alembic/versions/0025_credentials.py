"""Passwords and admin secret words get their own tables (P3-02). 0029 copies them.

Revision ID: 0025
Revises: 0024
"""

import sqlalchemy as sa

from alembic import op
from app.db.conventions import EMAIL_ADDRESS

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def _email() -> sa.Column[str]:
    """SQLite rebuilds the table for each change and would forget how this column compares."""
    return sa.Column("email", EMAIL_ADDRESS, nullable=False)


def _owner() -> sa.Column[int]:
    return sa.Column("user_id", BIG_ID, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)


def upgrade() -> None:
    """Create both tables; users.password_hash may be empty from now on."""
    op.create_table(
        "user_credentials",
        _owner(),
        sa.Column("password_hash", sa.String(300), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "admin_factors",
        _owner(),
        sa.Column("kind", sa.String(20), primary_key=True),
        sa.Column("secret_hash", sa.String(300), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("kind in ('secret_word')", name="kind"),
    )
    with op.batch_alter_table("users", reflect_args=[_email()]) as batch:
        batch.alter_column("password_hash", existing_type=sa.String(300), nullable=True)
    # The hosted database keeps row-level security on, like the other tables.
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE user_credentials ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE admin_factors ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop both tables. An account without a password gets a value that no password matches."""
    op.execute("UPDATE users SET password_hash = '' WHERE password_hash IS NULL")
    with op.batch_alter_table("users", reflect_args=[_email()]) as batch:
        batch.alter_column("password_hash", existing_type=sa.String(300), nullable=False)
    op.drop_table("admin_factors")
    op.drop_table("user_credentials")
