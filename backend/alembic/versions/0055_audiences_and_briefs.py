"""Audiences and briefs: what an ad should do and for whom (P5-07, ADR 0047).

A downgrade loses both tables. Lines of the audit log about them stay, without their subject.

Revision ID: 0055
Revises: 0054
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0055"
down_revision = "0054"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
JSON_DOCUMENT = sa.JSON().with_variant(JSONB(), "postgresql")
ACTIVE = sa.text("archived_at IS NULL")
TABLES = ("audiences", "briefs")
OLD_SUBJECTS = "'user', 'brand', 'product', 'ad'"
NEW_SUBJECTS = f"{OLD_SUBJECTS}, 'audience', 'brief'"
LANGUAGES = "language in ('en', 'bn')"


def _shared_columns(table: str) -> list[sa.Column]:
    """The random public id is for SQL written by hand; the app gives each row its own."""
    postgres = op.get_bind().dialect.name == "postgresql"
    random_id = sa.text("gen_random_uuid()" if postgres else "(lower(hex(randomblob(16))))")
    return [
        sa.Column("public_id", sa.Uuid(), server_default=random_id, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=f"pk_{table}"),
        sa.UniqueConstraint("workspace_id", "id", name=f"uq_{table}_workspace_id_id"),
    ]


def _allow_subjects(subjects: str) -> None:
    with op.batch_alter_table("audit_events") as batch:
        batch.drop_constraint("subject_type", type_="check")
        batch.create_check_constraint("subject_type", f"subject_type in ({subjects})")


def upgrade() -> None:
    """Create both tables and let the audit log name them."""
    op.create_table(
        "audiences",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("workspace_id", BIG_ID, nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("age_min", sa.SmallInteger(), nullable=False),
        sa.Column("age_max", sa.SmallInteger(), nullable=False),
        sa.Column("gender_focus", sa.String(10), nullable=False),
        sa.Column("location_type", sa.String(20), nullable=True),
        sa.Column("language", sa.String(2), nullable=False),
        sa.Column("reading_level", sa.String(20), nullable=False),
        sa.Column("spending", sa.String(10), nullable=True),
        sa.Column("interests", JSON_DOCUMENT, nullable=False),
        *_shared_columns("audiences"),
        sa.CheckConstraint(
            "age_min BETWEEN 13 AND 100 AND age_max BETWEEN 13 AND 100 AND age_min <= age_max", name="ages"
        ),
        sa.CheckConstraint("gender_focus in ('any', 'women', 'men')", name="gender_focus"),
        sa.CheckConstraint(
            "location_type in ('major_city', 'other_city', 'town', 'rural', 'abroad')", name="location_type"
        ),
        sa.CheckConstraint(LANGUAGES, name="language"),
        sa.CheckConstraint("reading_level in ('simple', 'everyday', 'professional')", name="reading_level"),
        sa.CheckConstraint("spending in ('budget', 'mid', 'premium')", name="spending"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], name="fk_audiences_workspace_id_workspaces", ondelete="RESTRICT"
        ),
    )
    op.create_index(
        "ix_audiences_workspace_id_lower_name",
        "audiences",
        ["workspace_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=ACTIVE,
        sqlite_where=ACTIVE,
    )
    op.create_table(
        "briefs",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("workspace_id", BIG_ID, nullable=False),
        sa.Column("product_id", BIG_ID, nullable=False),
        sa.Column("goal", sa.String(40), nullable=False),
        sa.Column("segment", sa.String(40), nullable=True),
        sa.Column("audience_id", BIG_ID, nullable=True),
        sa.Column("occasion", sa.String(40), nullable=True),
        sa.Column("offer_text", sa.String(200), nullable=True),
        sa.Column("offer_ends_on", sa.Date(), nullable=True),
        sa.Column("language", sa.String(2), nullable=False),
        sa.Column("size", sa.String(10), nullable=False),
        sa.Column("notes", sa.String(500), nullable=True),
        *_shared_columns("briefs"),
        sa.CheckConstraint("(segment IS NULL) <> (audience_id IS NULL)", name="buyers"),
        sa.CheckConstraint(LANGUAGES, name="language"),
        sa.CheckConstraint("size in ('fb', 'ig', 'story', 'banner')", name="size"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "product_id"],
            ["products.workspace_id", "products.id"],
            name="fk_briefs_workspace_id_product_id_products",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "audience_id"],
            ["audiences.workspace_id", "audiences.id"],
            name="fk_briefs_workspace_id_audience_id_audiences",
            ondelete="RESTRICT",
        ),
    )
    for column in ("product_id", "audience_id"):
        op.create_index(f"ix_briefs_{column}", "briefs", [column])
    for table in TABLES:
        op.create_index(f"ix_{table}_public_id", table, ["public_id"], unique=True)
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(
                f"CREATE TRIGGER trg_{table}_set_updated_at BEFORE UPDATE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
            )
    _allow_subjects(NEW_SUBJECTS)


def downgrade() -> None:
    """Drop both tables; the audit log no longer names what was in them."""
    op.execute(
        "UPDATE audit_events SET subject_type = NULL, subject_public_id = NULL "
        "WHERE subject_type IN ('audience', 'brief')"
    )
    _allow_subjects(OLD_SUBJECTS)
    for table in reversed(TABLES):
        op.drop_table(table)
