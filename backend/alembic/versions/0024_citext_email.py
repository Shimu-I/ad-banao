"""The database compares users.email without regard to case (P3-02).

citext comes with PostgreSQL and may be installed by the owner of the database. The upgrade stops when two accounts
differ only in the case of their email; the app has always stored lower-case.

Revision ID: 0024
Revises: 0023
"""

import sqlalchemy as sa

from alembic import op
from app.db.conventions import CREATE_CITEXT, EMAIL_ADDRESS

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None

OLD = sa.String(254)


def upgrade() -> None:
    """Make the column citext, or NOCASE on SQLite."""
    postgresql = op.get_bind().dialect.name == "postgresql"
    if postgresql:
        op.execute(CREATE_CITEXT)
    with op.batch_alter_table("users") as batch:
        batch.alter_column("email", existing_type=OLD, type_=EMAIL_ADDRESS, existing_nullable=False)


def downgrade() -> None:
    """Go back to a plain string. The extension stays: something else may use it."""
    with op.batch_alter_table("users") as batch:
        batch.alter_column("email", existing_type=EMAIL_ADDRESS, type_=OLD, existing_nullable=False)
