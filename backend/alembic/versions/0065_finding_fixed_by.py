"""Who repaired what a check found (P6-04, ADR 0059).

Revision ID: 0065
Revises: 0064
"""

import sqlalchemy as sa

from alembic import op

revision = "0065"
down_revision = "0064"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the column; findings from before were not repaired."""
    op.add_column("verification_findings", sa.Column("fixed_by", sa.String(20), nullable=True))


def downgrade() -> None:
    """Remove the column."""
    op.drop_column("verification_findings", "fixed_by")
