"""Versions of an ad, with their pictures, post texts and approval (P3-07, ADR 0011 and 0030).

Revision ID: 0042
Revises: 0041
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op
from app.db.conventions import RandomUuid

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
JSON_DOCUMENT = sa.JSON().with_variant(JSONB(), "postgresql")
COPY_SOURCES = "'you', 'basic', 'mixed', 'gemini', 'groq', 'openrouter', 'cloudflare', 'fake'"
SIZES = "'fb', 'ig', 'story', 'banner'"
PLATFORMS = "'facebook', 'whatsapp', 'fbreels', 'igreels'"
TABLES = ("ad_versions", "ad_renders", "ad_post_texts", "ad_approvals")


def upgrade() -> None:
    """Create the four tables, empty."""
    op.create_table(
        "ad_versions",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("public_id", sa.Uuid(), server_default=RandomUuid(), nullable=False),
        sa.Column("workspace_id", BIG_ID, nullable=False),
        sa.Column("ad_id", BIG_ID, nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("parent_version_id", BIG_ID, nullable=True),
        sa.Column("design_spec_id", BIG_ID, nullable=True),
        sa.Column("scene", JSON_DOCUMENT, nullable=True),
        sa.Column("scene_schema_version", sa.Integer(), nullable=False),
        sa.Column("renderer_version", sa.Integer(), nullable=True),
        sa.Column("content_hash", sa.String(64), nullable=True),
        sa.Column("copy_source", sa.String(20), nullable=False),
        sa.Column("created_by", BIG_ID, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_ad_versions"),
        sa.UniqueConstraint("ad_id", "version_no", name="uq_ad_versions_ad_id_version_no"),
        sa.UniqueConstraint("ad_id", "id", name="uq_ad_versions_ad_id_id"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_ad_versions_workspace_id_id"),
        sa.CheckConstraint("version_no > 0", name="version_no"),
        sa.CheckConstraint(f"copy_source in ({COPY_SOURCES})", name="copy_source"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "ad_id"],
            ["ads.workspace_id", "ads.id"],
            name="fk_ad_versions_workspace_id_ad_id_ads",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ad_id", "parent_version_id"],
            ["ad_versions.ad_id", "ad_versions.id"],
            name="fk_ad_versions_ad_id_parent_version_id_ad_versions",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_ad_versions_created_by_users", ondelete="SET NULL"
        ),
    )
    op.create_index("ix_ad_versions_public_id", "ad_versions", ["public_id"], unique=True)
    op.create_index("ix_ad_versions_created_by", "ad_versions", ["created_by"])
    op.create_table(
        "ad_renders",
        sa.Column("ad_version_id", BIG_ID, nullable=False),
        sa.Column("size", sa.String(10), nullable=False),
        sa.Column("workspace_id", BIG_ID, nullable=False),
        sa.Column("file_id", BIG_ID, nullable=False),
        sa.PrimaryKeyConstraint("ad_version_id", "size", name="pk_ad_renders"),
        sa.CheckConstraint(f"size in ({SIZES})", name="size"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "ad_version_id"],
            ["ad_versions.workspace_id", "ad_versions.id"],
            name="fk_ad_renders_workspace_id_ad_version_id_ad_versions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "file_id"],
            ["files.workspace_id", "files.id"],
            name="fk_ad_renders_workspace_id_file_id_files",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("ix_ad_renders_file_id", "ad_renders", ["file_id"])
    op.create_table(
        "ad_post_texts",
        sa.Column("ad_version_id", BIG_ID, nullable=False),
        sa.Column("platform", sa.String(20), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("ad_version_id", "platform", name="pk_ad_post_texts"),
        sa.CheckConstraint(f"platform in ({PLATFORMS})", name="platform"),
        sa.ForeignKeyConstraint(
            ["ad_version_id"],
            ["ad_versions.id"],
            name="fk_ad_post_texts_ad_version_id_ad_versions",
            ondelete="CASCADE",
        ),
    )
    op.create_table(
        "ad_approvals",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("ad_version_id", BIG_ID, nullable=False),
        sa.Column("approved_by", BIG_ID, nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_ad_approvals"),
        sa.UniqueConstraint("ad_version_id", name="uq_ad_approvals_ad_version_id"),
        sa.ForeignKeyConstraint(
            ["ad_version_id"],
            ["ad_versions.id"],
            name="fk_ad_approvals_ad_version_id_ad_versions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"], name="fk_ad_approvals_approved_by_users", ondelete="SET NULL"
        ),
    )
    op.create_index("ix_ad_approvals_approved_by", "ad_approvals", ["approved_by"])
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop them, and with them the history; the downgrade of 0044 put the current versions back on the ads."""
    for table in reversed(TABLES):
        op.drop_table(table)
