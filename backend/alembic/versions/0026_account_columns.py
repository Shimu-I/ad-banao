"""users: platform_role and status with checked values, and the canonical email (P3-02). 0029 fills them.

Revision ID: 0026
Revises: 0025
"""

import sqlalchemy as sa

from alembic import op
from app.db.conventions import EMAIL_ADDRESS

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def _email() -> sa.Column[str]:
    """SQLite rebuilds the table for each change and would forget how this column compares."""
    return sa.Column("email", EMAIL_ADDRESS, nullable=False)


CHECKS = {
    "platform_role": "platform_role in ('user', 'admin')",
    "status": "status in ('active', 'suspended')",
}


def upgrade() -> None:
    """Add the columns; code that does not know them gets a normal, active account."""
    with op.batch_alter_table("users", reflect_args=[_email()]) as batch:
        batch.add_column(sa.Column("platform_role", sa.String(10), nullable=False, server_default="user"))
        batch.add_column(sa.Column("status", sa.String(10), nullable=False, server_default="active"))
        batch.add_column(sa.Column("canonical_email", EMAIL_ADDRESS, nullable=True))
    with op.batch_alter_table("users", reflect_args=[_email()]) as batch:
        for name, rule in CHECKS.items():
            batch.create_check_constraint(op.f(f"ck_users_{name}"), rule)
        batch.create_index("ix_users_canonical_email", ["canonical_email"], unique=True)


def downgrade() -> None:
    """Drop the columns."""
    with op.batch_alter_table("users", reflect_args=[_email()]) as batch:
        batch.drop_index("ix_users_canonical_email")
        for name in CHECKS:
            batch.drop_constraint(op.f(f"ck_users_{name}"), type_="check")
    with op.batch_alter_table("users", reflect_args=[_email()]) as batch:
        for name in ("canonical_email", "status", "platform_role"):
            batch.drop_column(name)
