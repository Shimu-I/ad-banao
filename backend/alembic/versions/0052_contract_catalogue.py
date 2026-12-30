"""Drop the brand and product columns that P3-03 to P3-05 replaced, and the workspace triggers (P3-11, ADR 0037).

Not to be undone: a downgrade makes the columns again. It fills brands.user_id with an owner of the workspace, because
the code of 0050 needs it; the downgrades of 0040 and 0036 fill the others.

Revision ID: 0052
Revises: 0051
"""

import sqlalchemy as sa

from alembic import op
from app.db.conventions import JSON_DOCUMENT
from app.db.workspace_triggers import WorkspaceFromTrigger, create_workspace_triggers, drop_workspace_triggers

revision = "0052"
down_revision = "0051"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
ACTIVE = sa.text("archived_at IS NULL")
UNIQUE_NAMES = (
    ("ix_brands_workspace_id_lower_name", "brands", "workspace_id"),
    ("ix_products_brand_id_lower_name", "products", "brand_id"),
)
OWNER = "fk_brands_user_id_users"

BRANDS = ("logo_path", "primary_colors", "secondary_colors", "is_archived")
PRODUCTS = (
    "image_path",
    "image_sha256",
    "original_price",
    "specs",
    "allowed_claims",
    "key_features",
    "is_archived",
)

FILL_OWNER = """UPDATE brands SET user_id = coalesce(
    (SELECT min(m.user_id) FROM workspace_members m WHERE m.workspace_id = brands.workspace_id AND m.role = 'owner'),
    (SELECT w.created_by FROM workspaces w WHERE w.id = brands.workspace_id))"""


def _before_rebuild() -> None:
    """SQLite loses an index on an expression when it rebuilds a table."""
    for name, table, _ in UNIQUE_NAMES:
        op.drop_index(name, table_name=table)


def _after_rebuild() -> None:
    for name, table, home in UNIQUE_NAMES:
        op.create_index(
            name, table, [home, sa.text("lower(name)")], unique=True, postgresql_where=ACTIVE, sqlite_where=ACTIVE
        )


def _fill_owner() -> None:
    """Knowing the owner is not a change of the brand, so updated_at must stay."""
    postgresql = op.get_bind().dialect.name == "postgresql"
    if postgresql:
        op.execute("ALTER TABLE brands DISABLE TRIGGER trg_brands_set_updated_at")
    op.execute(FILL_OWNER)
    if postgresql:
        op.execute("ALTER TABLE brands ENABLE TRIGGER trg_brands_set_updated_at")


def upgrade() -> None:
    """Drop the triggers and the columns."""
    drop_workspace_triggers(op.get_bind())
    _before_rebuild()
    with op.batch_alter_table("brands") as batch:
        batch.drop_index("ix_brands_user_id")
        batch.drop_constraint(OWNER, type_="foreignkey")
        for name in ("user_id", *BRANDS):
            batch.drop_column(name)
        batch.alter_column("workspace_id", existing_type=BIG_ID, existing_nullable=False, server_default=None)
    with op.batch_alter_table("products") as batch:
        for name in PRODUCTS:
            batch.drop_column(name)
        batch.alter_column("workspace_id", existing_type=BIG_ID, existing_nullable=False, server_default=None)
    _after_rebuild()


def downgrade() -> None:
    """Make them again, with the owner of each brand."""
    _before_rebuild()
    op.add_column("brands", sa.Column("user_id", BIG_ID, nullable=True))
    _fill_owner()
    with op.batch_alter_table("brands") as batch:
        batch.alter_column("user_id", existing_type=BIG_ID, nullable=False)
        batch.create_foreign_key(OWNER, "users", ["user_id"], ["id"], ondelete="RESTRICT")
        batch.create_index("ix_brands_user_id", ["user_id"])
        batch.add_column(sa.Column("logo_path", sa.String(500)))
        for name in ("primary_colors", "secondary_colors"):
            batch.add_column(sa.Column(name, JSON_DOCUMENT, nullable=False, server_default="[]"))
        batch.add_column(sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.alter_column(
            "workspace_id", existing_type=BIG_ID, existing_nullable=False, server_default=WorkspaceFromTrigger()
        )
    with op.batch_alter_table("products") as batch:
        batch.add_column(sa.Column("image_path", sa.String(500)))
        batch.add_column(sa.Column("image_sha256", sa.String(64)))
        batch.add_column(sa.Column("original_price", sa.Numeric(12, 2)))
        for name, empty in (("specs", "{}"), ("allowed_claims", "[]"), ("key_features", "[]")):
            batch.add_column(sa.Column(name, JSON_DOCUMENT, nullable=False, server_default=empty))
        batch.add_column(sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.alter_column(
            "workspace_id", existing_type=BIG_ID, existing_nullable=False, server_default=WorkspaceFromTrigger()
        )
    _after_rebuild()
    create_workspace_triggers(op.get_bind())
