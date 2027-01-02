"""The photo of a product without its background, next to the photo it was cut from (P5-16, ADR 0055).

A downgrade loses the links; ads that show a cutout keep naming its picture, which the older code does not read.

Revision ID: 0061
Revises: 0060
"""

import sqlalchemy as sa

from alembic import op

revision = "0061"
down_revision = "0060"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
LINK = "fk_product_images_workspace_id_cutout_file_id_files"


def upgrade() -> None:
    """Add the link."""
    with op.batch_alter_table("product_images") as batch:
        batch.add_column(sa.Column("cutout_file_id", BIG_ID, nullable=True))
        batch.create_foreign_key(
            LINK, "files", ["workspace_id", "cutout_file_id"], ["workspace_id", "id"], ondelete="RESTRICT"
        )
        batch.create_index("ix_product_images_cutout_file_id", ["cutout_file_id"])


def downgrade() -> None:
    """Remove it."""
    with op.batch_alter_table("product_images") as batch:
        batch.drop_index("ix_product_images_cutout_file_id")
        batch.drop_constraint(LINK, type_="foreignkey")
        batch.drop_column("cutout_file_id")
