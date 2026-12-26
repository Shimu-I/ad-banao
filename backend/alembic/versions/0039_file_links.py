"""Logos and profile photos point at a row of files (P3-05).

Revision ID: 0039
Revises: 0038
"""

import sqlalchemy as sa

from alembic import op
from app.db.conventions import EMAIL_ADDRESS
from app.db.workspace_triggers import create_workspace_triggers, drop_workspace_triggers

revision = "0039"
down_revision = "0038"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
ACTIVE = sa.text("archived_at IS NULL")
NAME_INDEX = "ix_brands_workspace_id_lower_name"


def _emails() -> list[sa.Column[str]]:
    """SQLite rebuilds the table and would forget how these columns compare."""
    return [
        sa.Column("email", EMAIL_ADDRESS, nullable=False),
        sa.Column("canonical_email", EMAIL_ADDRESS, nullable=True),
    ]


def _before_rebuild() -> None:
    """SQLite loses the triggers and the index on an expression when it rebuilds brands."""
    drop_workspace_triggers(op.get_bind())
    op.drop_index(NAME_INDEX, table_name="brands")


def _after_rebuild() -> None:
    op.create_index(
        NAME_INDEX,
        "brands",
        ["workspace_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=ACTIVE,
        sqlite_where=ACTIVE,
    )
    create_workspace_triggers(op.get_bind())


def upgrade() -> None:
    """Add both links, empty."""
    _before_rebuild()
    with op.batch_alter_table("users", reflect_args=_emails()) as batch:
        batch.add_column(sa.Column("avatar_file_id", BIG_ID, nullable=True))
        batch.create_foreign_key(
            "fk_users_avatar_file_id_files", "files", ["avatar_file_id"], ["id"], ondelete="RESTRICT"
        )
        batch.create_index("ix_users_avatar_file_id", ["avatar_file_id"])
    with op.batch_alter_table("brands") as batch:
        batch.add_column(sa.Column("logo_file_id", BIG_ID, nullable=True))
        batch.create_foreign_key(
            "fk_brands_workspace_id_logo_file_id_files",
            "files",
            ["workspace_id", "logo_file_id"],
            ["workspace_id", "id"],
            ondelete="RESTRICT",
        )
        batch.create_index("ix_brands_logo_file_id", ["logo_file_id"])
    _after_rebuild()


def downgrade() -> None:
    """Drop them."""
    _before_rebuild()
    with op.batch_alter_table("brands") as batch:
        batch.drop_index("ix_brands_logo_file_id")
        batch.drop_constraint("fk_brands_workspace_id_logo_file_id_files", type_="foreignkey")
        batch.drop_column("logo_file_id")
    with op.batch_alter_table("users", reflect_args=_emails()) as batch:
        batch.drop_index("ix_users_avatar_file_id")
        batch.drop_constraint("fk_users_avatar_file_id_files", type_="foreignkey")
        batch.drop_column("avatar_file_id")
    _after_rebuild()
