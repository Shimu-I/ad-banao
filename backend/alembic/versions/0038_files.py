"""The catalogue of stored pictures, and which of them show a product (P3-05, ADR 0028).

Revision ID: 0038
Revises: 0037
"""

import sqlalchemy as sa

from alembic import op
from app.db.conventions import RandomUuid

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
KINDS = "'product_photo', 'logo', 'avatar', 'ad_render', 'background', 'background_library', 'cutout'"
NO_WORKSPACE = sa.text("workspace_id IS NULL")
PRIMARY = sa.text("is_primary")


def upgrade() -> None:
    """Create both tables, empty."""
    op.create_table(
        "files",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("public_id", sa.Uuid(), server_default=RandomUuid(), nullable=False),
        sa.Column("workspace_id", BIG_ID, nullable=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("storage_key", sa.String(500), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column("byte_size", sa.BigInteger(), nullable=True),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("created_by", BIG_ID, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_files"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_files_workspace_id_id"),
        sa.UniqueConstraint("workspace_id", "storage_key", name="uq_files_workspace_id_storage_key"),
        sa.CheckConstraint(f"kind in ({KINDS})", name="kind"),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"], name="fk_files_workspace_id_workspaces", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_files_created_by_users", ondelete="SET NULL"),
    )
    op.create_index("ix_files_public_id", "files", ["public_id"], unique=True)
    op.create_index("ix_files_storage_key", "files", ["storage_key"])
    op.create_index("ix_files_created_by", "files", ["created_by"])
    op.create_index(
        "ix_files_created_by_storage_key",
        "files",
        ["created_by", "storage_key"],
        unique=True,
        postgresql_where=NO_WORKSPACE,
        sqlite_where=NO_WORKSPACE,
    )
    op.create_table(
        "product_images",
        sa.Column("product_id", BIG_ID, nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("workspace_id", BIG_ID, nullable=False),
        sa.Column("file_id", BIG_ID, nullable=False),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.PrimaryKeyConstraint("product_id", "position", name="pk_product_images"),
        sa.UniqueConstraint("product_id", "file_id", name="uq_product_images_product_id_file_id"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "product_id"],
            ["products.workspace_id", "products.id"],
            name="fk_product_images_workspace_id_product_id_products",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "file_id"],
            ["files.workspace_id", "files.id"],
            name="fk_product_images_workspace_id_file_id_files",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("ix_product_images_file_id", "product_images", ["file_id"])
    op.create_index(
        "ix_product_images_product_id_primary",
        "product_images",
        ["product_id"],
        unique=True,
        postgresql_where=PRIMARY,
        sqlite_where=PRIMARY,
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE files ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE product_images ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop them; the downgrade of 0040 put the keys back into the old columns. No stored picture is touched."""
    op.drop_table("product_images")
    op.drop_table("files")
