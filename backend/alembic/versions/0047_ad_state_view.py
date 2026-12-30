"""The status of an ad comes from the view v_ad_state; the old column is no longer written (P3-08, ADR 0031).

Revision ID: 0047
Revises: 0046
"""

import sqlalchemy as sa

from alembic import op
from app.db.ad_state import create_ad_state_view, drop_ad_state_view
from app.db.workspace_triggers import create_workspace_triggers, drop_workspace_triggers

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None


def _default_status(value: str | None) -> None:
    """SQLite rebuilds the table and would lose its triggers."""
    drop_workspace_triggers(op.get_bind())
    with op.batch_alter_table("ads") as batch:
        batch.alter_column("status", server_default=value, existing_type=sa.String(20), existing_nullable=False)
    create_workspace_triggers(op.get_bind())


def upgrade() -> None:
    """Give the old column a default, because new ads leave it out, and create the view."""
    _default_status("draft")
    create_ad_state_view(op.get_bind())


def downgrade() -> None:
    """Remove both; the downgrade of 0046 fills the old column."""
    drop_ad_state_view(op.get_bind())
    _default_status(None)
