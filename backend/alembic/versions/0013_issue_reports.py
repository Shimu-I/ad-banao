"""Issue reports: problems people report from the ad maker, answered by admins.

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the issue_reports table (the row stays, with no person, if the account is deleted)."""
    op.create_table(
        "issue_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("page", sa.String(40), nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("reply", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_issue_reports_user_id", "issue_reports", ["user_id"])
    op.create_index("ix_issue_reports_status", "issue_reports", ["status"])
    op.create_index("ix_issue_reports_created_at", "issue_reports", ["created_at"])
    # The hosted database keeps row-level security on, like the other tables.
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE issue_reports ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop the issue_reports table."""
    op.drop_index("ix_issue_reports_created_at", table_name="issue_reports")
    op.drop_index("ix_issue_reports_status", table_name="issue_reports")
    op.drop_index("ix_issue_reports_user_id", table_name="issue_reports")
    op.drop_table("issue_reports")
