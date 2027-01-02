"""Designs planned for a brief, and the link from an ad version to the design it was made from (P5-10, ADR 0049).

A downgrade loses the designs. No version names one yet, so the link itself loses nothing.

Revision ID: 0057
Revises: 0056
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op
from app.db.ad_state import create_ad_state_view, drop_ad_state_view

revision = "0057"
down_revision = "0056"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
JSON_DOCUMENT = sa.JSON().with_variant(JSONB(), "postgresql")
SOURCES = "'you', 'basic', 'mixed', 'gemini', 'groq', 'openrouter', 'cloudflare', 'fake'"
LINK = "fk_ad_versions_workspace_id_design_spec_id_design_specs"


def upgrade() -> None:
    """Create the table and the link. SQLite copies ad_versions for that, so the view on it is made again."""
    connection = op.get_bind()
    postgres = connection.dialect.name == "postgresql"
    random_id = sa.text("gen_random_uuid()" if postgres else "(lower(hex(randomblob(16))))")
    op.create_table(
        "design_specs",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("workspace_id", BIG_ID, nullable=False),
        sa.Column("brief_id", BIG_ID, nullable=False),
        sa.Column("playbook_version", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("spec", JSON_DOCUMENT, nullable=False),
        sa.Column("created_by", BIG_ID, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("public_id", sa.Uuid(), server_default=random_id, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_design_specs"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_design_specs_workspace_id_id"),
        sa.CheckConstraint(f"source in ({SOURCES})", name="source"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "brief_id"],
            ["briefs.workspace_id", "briefs.id"],
            name="fk_design_specs_workspace_id_brief_id_briefs",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_design_specs_created_by_users", ondelete="SET NULL"
        ),
    )
    for column in ("brief_id", "created_by"):
        op.create_index(f"ix_design_specs_{column}", "design_specs", [column])
    op.create_index("ix_design_specs_public_id", "design_specs", ["public_id"], unique=True)
    if postgres:
        op.execute("ALTER TABLE design_specs ENABLE ROW LEVEL SECURITY")
    drop_ad_state_view(connection)
    with op.batch_alter_table("ad_versions") as batch:
        batch.create_foreign_key(
            LINK, "design_specs", ["workspace_id", "design_spec_id"], ["workspace_id", "id"], ondelete="RESTRICT"
        )
        batch.create_index("ix_ad_versions_design_spec_id", ["design_spec_id"])
    create_ad_state_view(connection)


def downgrade() -> None:
    """Take the link away, with the ids in it, and drop the table."""
    connection = op.get_bind()
    drop_ad_state_view(connection)
    with op.batch_alter_table("ad_versions") as batch:
        batch.drop_index("ix_ad_versions_design_spec_id")
        batch.drop_constraint(LINK, type_="foreignkey")
    create_ad_state_view(connection)
    op.execute("UPDATE ad_versions SET design_spec_id = NULL WHERE design_spec_id IS NOT NULL")
    op.drop_table("design_specs")
