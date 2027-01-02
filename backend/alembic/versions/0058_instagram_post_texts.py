"""Allow a post text for Instagram, next to the ones for its Reels (P5-12, ADR 0051).

Revision ID: 0058
Revises: 0057
"""

from alembic import op

revision = "0058"
down_revision = "0057"
branch_labels = None
depends_on = None

BEFORE = "'facebook', 'whatsapp', 'fbreels', 'igreels'"
AFTER = f"{BEFORE}, 'instagram'"


def _allow(platforms: str) -> None:
    with op.batch_alter_table("ad_post_texts") as batch:
        batch.drop_constraint("platform", type_="check")
        batch.create_check_constraint("platform", f"platform in ({platforms})")


def upgrade() -> None:
    """Let the table hold the new platform."""
    _allow(AFTER)


def downgrade() -> None:
    """Go back to four platforms. The texts for Instagram leave this table; each stays in the scene of its version."""
    op.execute("DELETE FROM ad_post_texts WHERE platform = 'instagram'")
    _allow(BEFORE)
