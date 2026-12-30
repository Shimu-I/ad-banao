"""An ad points at its current version, and a check at the version it looked at (P3-07).

Revision ID: 0043
Revises: 0042
"""

import sqlalchemy as sa

from alembic import op
from app.db.workspace_triggers import create_workspace_triggers, drop_workspace_triggers

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
CURRENT = "fk_ads_id_current_version_id_ad_versions"
CHECKED = "fk_verification_reports_ad_version_id_ad_versions"


def upgrade() -> None:
    """Add both links, empty. SQLite rebuilds the tables and would lose the triggers of ads."""
    drop_workspace_triggers(op.get_bind())
    with op.batch_alter_table("ads") as batch:
        batch.add_column(sa.Column("current_version_id", BIG_ID, nullable=True))
        batch.create_foreign_key(
            CURRENT,
            "ad_versions",
            ["id", "current_version_id"],
            ["ad_id", "id"],
            deferrable=True,
            initially="DEFERRED",
        )
    create_workspace_triggers(op.get_bind())
    with op.batch_alter_table("verification_reports") as batch:
        batch.add_column(sa.Column("ad_version_id", BIG_ID, nullable=True))
        batch.create_foreign_key(CHECKED, "ad_versions", ["ad_version_id"], ["id"], ondelete="CASCADE")
        batch.create_index("ix_verification_reports_ad_version_id", ["ad_version_id"])


def downgrade() -> None:
    """Drop them."""
    with op.batch_alter_table("verification_reports") as batch:
        batch.drop_index("ix_verification_reports_ad_version_id")
        batch.drop_constraint(CHECKED, type_="foreignkey")
        batch.drop_column("ad_version_id")
    drop_workspace_triggers(op.get_bind())
    with op.batch_alter_table("ads") as batch:
        batch.drop_constraint(CURRENT, type_="foreignkey")
        batch.drop_column("current_version_id")
    create_workspace_triggers(op.get_bind())
