"""one_time_codes: also holds the typed code of the same email; sent_at and consumed_at replace two columns (P3-02).

Revision ID: 0028
Revises: 0027
"""

import sqlalchemy as sa

from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the columns; created_at gets a default, because the app no longer writes it."""
    moment = sa.DateTime(timezone=True)
    recreate = "always" if op.get_bind().dialect.name == "sqlite" else "never"  # SQLite cannot add this default
    with op.batch_alter_table("one_time_codes", recreate=recreate) as batch:
        batch.add_column(sa.Column("code_hash", sa.String(64), nullable=True))
        batch.add_column(sa.Column("sent_at", moment, nullable=False, server_default=sa.func.now()))
        batch.add_column(sa.Column("consumed_at", moment, nullable=True))
        batch.alter_column("created_at", existing_type=moment, server_default=sa.func.now())


def downgrade() -> None:
    """Drop them."""
    with op.batch_alter_table("one_time_codes") as batch:
        batch.alter_column("created_at", existing_type=sa.DateTime(timezone=True), server_default=None)
        for name in ("consumed_at", "sent_at", "code_hash"):
            batch.drop_column(name)
