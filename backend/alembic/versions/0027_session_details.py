"""user_sessions: when it was last used, from which browser, and since when it may open the admin area (P3-02).

Sessions that exist count as used now, so nobody is signed out by the new idle limit.

Revision ID: 0027
Revises: 0026
"""

import sqlalchemy as sa

from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

COLUMNS = ("admin_verified_at", "ip_hash", "user_agent", "last_seen_at")


def upgrade() -> None:
    """Add the columns."""
    recreate = "always" if op.get_bind().dialect.name == "sqlite" else "never"  # SQLite cannot add this default
    with op.batch_alter_table("user_sessions", recreate=recreate) as batch:
        batch.add_column(
            sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
        )
        batch.add_column(sa.Column("user_agent", sa.String(300), nullable=True))
        batch.add_column(sa.Column("ip_hash", sa.String(64), nullable=True))
        batch.add_column(sa.Column("admin_verified_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    """Drop them."""
    with op.batch_alter_table("user_sessions") as batch:
        for name in COLUMNS:
            batch.drop_column(name)
