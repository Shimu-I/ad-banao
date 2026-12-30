"""Tables for the details of brands and products, and the currencies (P3-04, ADR 0027).

Revision ID: 0034
Revises: 0033
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
JSON_DOCUMENT = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
HEX_COLOR = "length(hex) = 7 AND substr(hex, 1, 1) = '#' AND ltrim(substr(hex, 2), '0123456789abcdef') = ''"
TRAITS = "'friendly', 'premium', 'playful', 'trustworthy', 'traditional', 'modern', 'bold', 'calm'"
TABLES = (
    "currencies",
    "brand_colors",
    "brand_traits",
    "brand_word_rules",
    "product_features",
    "product_claims",
    "product_specs",
)


def _parent(table: str, parent: str) -> tuple[sa.Column, sa.ForeignKeyConstraint]:
    link = f"{parent}_id"
    return (
        sa.Column(link, BIG_ID, nullable=False),
        sa.ForeignKeyConstraint([link], [f"{parent}s.id"], name=f"fk_{table}_{link}_{parent}s", ondelete="CASCADE"),
    )


def upgrade() -> None:
    """Create the seven empty tables."""
    op.create_table(
        "currencies",
        sa.Column("code", sa.String(3), nullable=False),
        sa.Column("symbol", sa.String(5), nullable=False),
        sa.Column("minor_units", sa.SmallInteger(), nullable=False),
        sa.PrimaryKeyConstraint("code", name="pk_currencies"),
    )
    op.create_table(
        "brand_colors",
        *_parent("brand_colors", "brand"),
        sa.Column("role", sa.String(10), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("hex", sa.String(7), nullable=False),
        sa.PrimaryKeyConstraint("brand_id", "role", "position", name="pk_brand_colors"),
        sa.CheckConstraint("role in ('primary', 'secondary')", name="role"),
        sa.CheckConstraint(HEX_COLOR, name="hex"),
    )
    op.create_table(
        "brand_traits",
        *_parent("brand_traits", "brand"),
        sa.Column("trait", sa.String(20), nullable=False),
        sa.PrimaryKeyConstraint("brand_id", "trait", name="pk_brand_traits"),
        sa.CheckConstraint(f"trait in ({TRAITS})", name="trait"),
    )
    op.create_table(
        "brand_word_rules",
        *_parent("brand_word_rules", "brand"),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("phrase", sa.String(100), nullable=False),
        sa.PrimaryKeyConstraint("brand_id", "kind", "phrase", name="pk_brand_word_rules"),
        sa.CheckConstraint("kind in ('always', 'never')", name="kind"),
    )
    op.create_table(
        "product_features",
        *_parent("product_features", "product"),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text", sa.String(300), nullable=False),
        sa.PrimaryKeyConstraint("product_id", "position", name="pk_product_features"),
    )
    op.create_table(
        "product_claims",
        sa.Column("id", BIG_ID, nullable=False),
        *_parent("product_claims", "product"),
        sa.Column("text", sa.String(300), nullable=False),
        sa.Column("created_by", BIG_ID, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_product_claims"),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name="fk_product_claims_created_by_users", ondelete="SET NULL"
        ),
    )
    op.create_index("ix_product_claims_product_id", "product_claims", ["product_id"])
    op.create_index("ix_product_claims_created_by", "product_claims", ["created_by"])
    op.create_table(
        "product_specs",
        *_parent("product_specs", "product"),
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("value", JSON_DOCUMENT, nullable=False),
        sa.PrimaryKeyConstraint("product_id", "key", name="pk_product_specs"),
    )
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop them; the downgrade of 0036 put their contents back into brands and products."""
    for table in reversed(TABLES):
        op.drop_table(table)
