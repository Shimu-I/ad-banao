"""The code and the values of a finding's message, so that a page can say it in Bangla (P6-01, ADR 0056).

Findings from before have neither; pages show their English sentence. A downgrade loses only these two.

Revision ID: 0062
Revises: 0061
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0062"
down_revision = "0061"
branch_labels = None
depends_on = None

JSON_DOCUMENT = sa.JSON().with_variant(JSONB(), "postgresql")


def upgrade() -> None:
    """Add both."""
    with op.batch_alter_table("verification_findings") as batch:
        batch.add_column(sa.Column("message_code", sa.String(50), nullable=True))
        batch.add_column(sa.Column("message_values", JSON_DOCUMENT, nullable=True))


def downgrade() -> None:
    """Remove both."""
    with op.batch_alter_table("verification_findings") as batch:
        batch.drop_column("message_values")
        batch.drop_column("message_code")
