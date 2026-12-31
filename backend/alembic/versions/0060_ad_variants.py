"""Three drawn suggestions for a brief, and the events of picking one or asking for others (P5-15, ADR 0054).

A downgrade loses the suggestions, which live for a day anyway, and the counts of today's. A picked ad counts as a
created one again; the lines about asking for others are lost.

Revision ID: 0060
Revises: 0059
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0060"
down_revision = "0059"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
JSON_DOCUMENT = sa.JSON().with_variant(JSONB(), "postgresql")
EVENTS_BEFORE = (
    "'created', 'edited', 'rewritten', 'background_painted', 'reverted', 'checked', 'approved', 'downloaded'"
)
EVENTS_AFTER = f"{EVENTS_BEFORE}, 'picked', 'regenerated'"
KINDS_BEFORE = "'ai_background'"
KINDS_AFTER = f"{KINDS_BEFORE}, 'ad_variants'"
FILES = {
    "picture_file_id": "fk_ad_variants_workspace_id_picture_file_id_files",
    "background_file_id": "fk_ad_variants_workspace_id_background_file_id_files",
}


def _allow_kinds(kinds: str) -> None:
    with op.batch_alter_table("ai_usage") as batch:
        batch.drop_constraint("kind", type_="check")
        batch.create_check_constraint("kind", f"kind in ({kinds})")


def upgrade() -> None:
    """Create the table, and let an event be about a brief."""
    op.create_table(
        "ad_variants",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("workspace_id", BIG_ID, nullable=False),
        sa.Column("design_spec_id", BIG_ID, nullable=False),
        sa.Column("number", sa.SmallInteger(), nullable=False),
        sa.Column("scene", JSON_DOCUMENT, nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("renderer_version", sa.Integer(), nullable=False),
        sa.Column("background_source", sa.String(20), nullable=False),
        sa.Column("picture_file_id", BIG_ID, nullable=False),
        sa.Column("background_file_id", BIG_ID, nullable=True),
        sa.Column("ad_id", BIG_ID, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_ad_variants"),
        sa.UniqueConstraint("design_spec_id", "number", name="uq_ad_variants_design_spec_id_number"),
        sa.CheckConstraint("number BETWEEN 1 AND 3", name="number"),
        sa.CheckConstraint("background_source in ('library', 'generated', 'procedural')", name="background_source"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "design_spec_id"],
            ["design_specs.workspace_id", "design_specs.id"],
            name="fk_ad_variants_workspace_id_design_spec_id_design_specs",
            ondelete="CASCADE",
        ),
        *(
            sa.ForeignKeyConstraint(
                ["workspace_id", column], ["files.workspace_id", "files.id"], name=name, ondelete="RESTRICT"
            )
            for column, name in FILES.items()
        ),
        sa.ForeignKeyConstraint(["ad_id"], ["ads.id"], name="fk_ad_variants_ad_id_ads", ondelete="SET NULL"),
    )
    for column in (*FILES, "ad_id", "created_at"):
        op.create_index(f"ix_ad_variants_{column}", "ad_variants", [column])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE ad_variants ENABLE ROW LEVEL SECURITY")
    with op.batch_alter_table("ad_events") as batch:
        batch.add_column(sa.Column("brief_id", BIG_ID, nullable=True))
        batch.alter_column("ad_id", existing_type=BIG_ID, nullable=True)
        batch.alter_column("ad_version_id", existing_type=BIG_ID, nullable=True)
        batch.drop_constraint("event", type_="check")
        batch.create_check_constraint("event", f"event in ({EVENTS_AFTER})")
        batch.create_check_constraint("ad", "(ad_id IS NULL) = (ad_version_id IS NULL)")
        batch.create_check_constraint("subject", "ad_id IS NOT NULL OR brief_id IS NOT NULL")
        batch.create_foreign_key("fk_ad_events_brief_id_briefs", "briefs", ["brief_id"], ["id"], ondelete="CASCADE")
        batch.create_index("ix_ad_events_brief_id", ["brief_id"])
    _allow_kinds(KINDS_AFTER)


def downgrade() -> None:
    """Put the events back as they were and drop the table."""
    op.execute("DELETE FROM ai_usage WHERE kind = 'ad_variants'")
    _allow_kinds(KINDS_BEFORE)
    op.execute("DELETE FROM ad_events WHERE ad_id IS NULL")
    op.execute("UPDATE ad_events SET event = 'created' WHERE event = 'picked'")
    with op.batch_alter_table("ad_events") as batch:
        batch.drop_index("ix_ad_events_brief_id")
        batch.drop_constraint("fk_ad_events_brief_id_briefs", type_="foreignkey")
        batch.drop_constraint("subject", type_="check")
        batch.drop_constraint("ad", type_="check")
        batch.drop_constraint("event", type_="check")
        batch.create_check_constraint("event", f"event in ({EVENTS_BEFORE})")
        batch.alter_column("ad_version_id", existing_type=BIG_ID, nullable=False)
        batch.alter_column("ad_id", existing_type=BIG_ID, nullable=False)
        batch.drop_column("brief_id")
    op.drop_table("ad_variants")
