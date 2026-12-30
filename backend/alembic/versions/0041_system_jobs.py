"""Jobs that no person asked for, such as the daily file clean-up (P3-06, ADR 0029).

Revision ID: 0041
Revises: 0040
"""

import sqlalchemy as sa

from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
WAITING = sa.text("user_id IS NULL AND finished_at IS NULL")


def upgrade() -> None:
    """Let a job have no person, and allow one unfinished job of each such kind."""
    with op.batch_alter_table("jobs") as batch:
        batch.alter_column("user_id", existing_type=BIG_ID, nullable=True)
    op.create_index(
        "ix_jobs_kind_waiting", "jobs", ["kind"], unique=True, postgresql_where=WAITING, sqlite_where=WAITING
    )


def downgrade() -> None:
    """Delete those jobs (the old code cannot run them; they hold nothing of a person) and require a person again."""
    op.drop_index("ix_jobs_kind_waiting", table_name="jobs")
    op.execute("DELETE FROM jobs WHERE user_id IS NULL")
    with op.batch_alter_table("jobs") as batch:
        batch.alter_column("user_id", existing_type=BIG_ID, nullable=False)
