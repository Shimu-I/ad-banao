"""Drop what ads copied from their versions, the old check reports and the old activity log (P3-11, ADR 0037).

From here on every ad has a current version. Not to be undone: a downgrade makes the columns and tables again. It fills
the words from the current version, because the code of 0050 reads them; the downgrades of 0050, 0046 and 0044 fill the
rest. Reports of content that was gone before P3-07 have no run and come back from a backup only.

Revision ID: 0053
Revises: 0052
"""

import sqlalchemy as sa

from alembic import op
from app.db.ad_state import create_ad_state_view, drop_ad_state_view
from app.db.conventions import JSON_DOCUMENT
from app.db.workspace_triggers import WorkspaceFromTrigger

revision = "0053"
down_revision = "0052"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
MOMENT = sa.DateTime(timezone=True)

WITHOUT_VERSION = "SELECT count(*) FROM ads WHERE current_version_id IS NULL"
WITHOUT_SCENE = """SELECT count(*) FROM ads JOIN ad_versions v ON v.id = ads.current_version_id
    WHERE v.scene IS NULL AND coalesce(ads.headline, ads.caption, ads.description, '') <> ''"""

ADS = (
    "headline",
    "caption",
    "description",
    "language",
    "template_name",
    "status",
    "rendered_image_path",
    "scene",
    "content_hash",
    "approved_content_hash",
    "approved_at",
)

OLD_ADS = sa.table("ads", *map(sa.column, ("current_version_id", *ADS)))
VERSIONS = sa.table("ad_versions", sa.column("id"), sa.column("scene", sa.JSON()))
NAMES = {"headline": 300, "tagline": None, "description": None, "language": 10, "template": 100}
COLUMN_OF = {"tagline": "caption", "template": "template_name"}


def _updated_at_trigger(connection: sa.Connection, state: str) -> None:
    """Writing the same words in another place is not a change of the ad, so updated_at must stay."""
    if connection.dialect.name == "postgresql":
        op.execute("SET CONSTRAINTS ALL IMMEDIATE")  # PostgreSQL alters no table that still has checks waiting
        op.execute(f"ALTER TABLE ads {state} TRIGGER trg_ads_set_updated_at")


def _fill_words(connection: sa.Connection) -> None:
    words: dict[str, sa.ColumnElement[str]] = {}
    for name, length in NAMES.items():
        text = VERSIONS.c.scene[name].as_string()
        found = (
            sa.select(sa.func.substr(text, 1, length) if length else text)
            .where(VERSIONS.c.id == OLD_ADS.c.current_version_id)
            .scalar_subquery()
        )
        words[COLUMN_OF.get(name, name)] = sa.func.coalesce(found, "en") if name == "language" else found
    _updated_at_trigger(connection, "DISABLE")
    connection.execute(sa.update(OLD_ADS).values(words))
    _updated_at_trigger(connection, "ENABLE")


def upgrade() -> None:
    """Drop them, unless an ad would lose something.

    Raises:
        RuntimeError: Some ads have no version, or words that their version does not have.
    """
    connection = op.get_bind()
    if left := connection.scalar(sa.text(WITHOUT_VERSION)):
        raise RuntimeError(f"{left} ads have no version; nothing was dropped.")
    if left := connection.scalar(sa.text(WITHOUT_SCENE)):
        raise RuntimeError(f"{left} ads have words but no saved design to keep them; nothing was dropped.")
    drop_ad_state_view(connection)
    with op.batch_alter_table("ads") as batch:
        for name in ADS:
            batch.drop_column(name)
        batch.alter_column("current_version_id", existing_type=BIG_ID, nullable=False)
        batch.alter_column("workspace_id", existing_type=BIG_ID, existing_nullable=False, server_default=None)
    create_ad_state_view(connection)
    for table in ("verification_checks", "verification_reports", "activity_events"):
        op.drop_table(table)


def _create_activity_events() -> None:
    op.create_table(
        "activity_events",
        sa.Column("id", BIG_ID, primary_key=True),
        sa.Column("user_id", BIG_ID, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("actor_id", BIG_ID, sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("detail", sa.String(300)),
        sa.Column("created_at", MOMENT, nullable=False),
    )
    for name in ("user_id", "event_type", "created_at"):
        op.create_index(f"ix_activity_events_{name}", "activity_events", [name])


def _create_reports() -> None:
    op.create_table(
        "verification_reports",
        sa.Column("id", BIG_ID, primary_key=True),
        sa.Column("ad_id", BIG_ID, sa.ForeignKey("ads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ad_version_id", BIG_ID, sa.ForeignKey("ad_versions.id", ondelete="CASCADE")),
        sa.Column("content_hash", sa.String(64)),
        sa.Column("created_at", MOMENT, nullable=False),
    )
    for name in ("ad_id", "ad_version_id"):
        op.create_index(f"ix_verification_reports_{name}", "verification_reports", [name])
    op.create_table(
        "verification_checks",
        sa.Column("id", BIG_ID, primary_key=True),
        sa.Column("report_id", BIG_ID, sa.ForeignKey("verification_reports.id", ondelete="CASCADE"), nullable=False),
        sa.Column("module", sa.String(20), nullable=False),
        sa.Column("result", sa.String(20), nullable=False),
        sa.Column("severity", sa.String(20)),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("suggestion", sa.Text()),
        sa.Column("evidence", JSON_DOCUMENT),
    )
    op.create_index("ix_verification_checks_report_id", "verification_checks", ["report_id"])


def downgrade() -> None:
    """Make them again, with the words of each ad."""
    connection = op.get_bind()
    drop_ad_state_view(connection)
    with op.batch_alter_table("ads") as batch:
        batch.alter_column("current_version_id", existing_type=BIG_ID, nullable=True)
        batch.alter_column(
            "workspace_id", existing_type=BIG_ID, existing_nullable=False, server_default=WorkspaceFromTrigger()
        )
        batch.add_column(sa.Column("headline", sa.String(300)))
        batch.add_column(sa.Column("caption", sa.Text()))
        batch.add_column(sa.Column("description", sa.Text()))
        batch.add_column(sa.Column("language", sa.String(10)))
        batch.add_column(sa.Column("template_name", sa.String(100)))
        batch.add_column(sa.Column("status", sa.String(20), nullable=False, server_default="draft"))
        batch.add_column(sa.Column("rendered_image_path", sa.String(500)))
        batch.add_column(sa.Column("scene", JSON_DOCUMENT))
        batch.add_column(sa.Column("content_hash", sa.String(64)))
        batch.add_column(sa.Column("approved_content_hash", sa.String(64)))
        batch.add_column(sa.Column("approved_at", MOMENT))
    _fill_words(connection)
    with op.batch_alter_table("ads") as batch:
        batch.alter_column("language", existing_type=sa.String(10), nullable=False)
    create_ad_state_view(connection)
    _create_reports()
    _create_activity_events()
    if connection.dialect.name == "postgresql":  # the public roles of Supabase must not read them (as in 0045 and 0049)
        for table in ("verification_reports", "verification_checks", "activity_events"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
