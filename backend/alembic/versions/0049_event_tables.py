"""The audit log with its subject, workspace and request, and the events of an ad (P3-10, ADR 0033).

Revision ID: 0049
Revises: 0048
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
JSON_DOCUMENT = sa.JSON().with_variant(JSONB(), "postgresql")
SUBJECTS = "'user', 'brand', 'product', 'ad'"
AD_EVENTS = "'created', 'edited', 'rewritten', 'background_painted', 'reverted', 'checked', 'approved', 'downloaded'"
TABLES = ("audit_events", "ad_events")


def upgrade() -> None:
    """Create both tables; the next revision copies the old activity log."""
    op.create_table(
        "audit_events",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actor_user_id", BIG_ID, nullable=True),
        sa.Column("workspace_id", BIG_ID, nullable=True),
        sa.Column("subject_type", sa.String(20), nullable=True),
        sa.Column("subject_public_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("metadata", JSON_DOCUMENT, server_default="{}", nullable=False),
        sa.Column("request_id", sa.String(64), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_audit_events"),
        sa.CheckConstraint(f"subject_type in ({SUBJECTS})", name="subject_type"),
        sa.CheckConstraint("(subject_type is null) = (subject_public_id is null)", name="subject"),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["users.id"], name="fk_audit_events_actor_user_id_users", ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], name="fk_audit_events_workspace_id_workspaces", ondelete="SET NULL"
        ),
    )
    for column in ("occurred_at", "subject_public_id", "action"):
        op.create_index(f"ix_audit_events_{column}", "audit_events", [column])
    for column in ("workspace_id", "actor_user_id"):
        name = f"ix_audit_events_{column}_occurred_at"
        op.create_index(name, "audit_events", [column, "occurred_at"])
    op.create_table(
        "ad_events",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("ad_id", BIG_ID, nullable=False),
        sa.Column("ad_version_id", BIG_ID, nullable=False),
        sa.Column("event", sa.String(20), nullable=False),
        sa.Column("metadata", JSON_DOCUMENT, server_default="{}", nullable=False),
        sa.Column("created_by", BIG_ID, nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_ad_events"),
        sa.CheckConstraint(f"event in ({AD_EVENTS})", name="event"),
        sa.ForeignKeyConstraint(["ad_id"], ["ads.id"], name="fk_ad_events_ad_id_ads", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["ad_version_id"], ["ad_versions.id"], name="fk_ad_events_ad_version_id_ad_versions", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_ad_events_created_by_users", ondelete="SET NULL"
        ),
    )
    for columns in (["ad_id"], ["ad_version_id"], ["event", "occurred_at"]):
        op.create_index(f"ix_ad_events_{'_'.join(columns)}", "ad_events", columns)
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop them. The downgrade of 0050 put the audit lines back; the events of the ads are lost."""
    for table in reversed(TABLES):
        op.drop_table(table)
