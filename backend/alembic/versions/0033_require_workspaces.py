"""Every brand, product and ad has a workspace, and its parent is in the same one (P3-03, ADR 0026).

Triggers name the workspace for the code that does not know the column yet.

Revision ID: 0033
Revises: 0032
"""

import sqlalchemy as sa

from alembic import op
from app.db.workspace_triggers import (
    WorkspaceFromTrigger,
    create_workspace_triggers,
    drop_workspace_triggers,
)

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
CHILDREN = (("products", "brand_id", "brands"), ("ads", "product_id", "products"))


def upgrade() -> None:
    """Refuse rows without a workspace and links between two workspaces."""
    for table in ("brands", "products", "ads"):
        with op.batch_alter_table(table) as batch:
            batch.alter_column(
                "workspace_id", existing_type=BIG_ID, nullable=False, server_default=WorkspaceFromTrigger()
            )
            batch.create_unique_constraint(f"uq_{table}_workspace_id_id", ["workspace_id", "id"])
    with op.batch_alter_table("brands") as batch:
        batch.create_foreign_key(
            "fk_brands_workspace_id_workspaces", "workspaces", ["workspace_id"], ["id"], ondelete="RESTRICT"
        )
    for table, link, parent in CHILDREN:
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"fk_{table}_{link}_{parent}", type_="foreignkey")
            batch.create_foreign_key(
                f"fk_{table}_workspace_id_{link}_{parent}",
                parent,
                ["workspace_id", link],
                ["workspace_id", "id"],
                ondelete="RESTRICT",
            )
    create_workspace_triggers(op.get_bind())


def downgrade() -> None:
    """Back to empty-able columns and links by id alone."""
    drop_workspace_triggers(op.get_bind())
    for table, link, parent in reversed(CHILDREN):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"fk_{table}_workspace_id_{link}_{parent}", type_="foreignkey")
            batch.create_foreign_key(f"fk_{table}_{link}_{parent}", parent, [link], ["id"], ondelete="RESTRICT")
    with op.batch_alter_table("brands") as batch:
        batch.drop_constraint("fk_brands_workspace_id_workspaces", type_="foreignkey")
    for table in ("ads", "products", "brands"):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"uq_{table}_workspace_id_id", type_="unique")
            batch.alter_column("workspace_id", existing_type=BIG_ID, nullable=True, server_default=None)
