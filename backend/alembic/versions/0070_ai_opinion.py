"""The rule for an AI's opinion on a finished ad, in a part of its own (P6-12, ADR 0065).

A downgrade removes the opinions; they are advice, so the outcome of each run is the same without them.

Revision ID: 0070
Revises: 0069
"""

import sqlalchemy as sa

from alembic import op

revision = "0070"
down_revision = "0069"
branch_labels = None
depends_on = None

CODE = "ai_opinion"
MODULES_BEFORE = "'price', 'ocr', 'claims', 'brand', 'integrity', 'quality'"
MODULES_AFTER = f"{MODULES_BEFORE}, 'opinion'"

check_rules = sa.table(
    "check_rules",
    sa.column("code", sa.String),
    sa.column("module", sa.String),
    sa.column("tier", sa.SmallInteger),
    sa.column("default_severity", sa.String),
    sa.column("blocking", sa.Boolean),
    sa.column("description", sa.Text),
)
findings = sa.table("verification_findings", sa.column("rule_code", sa.String))


def _allow_modules(modules: str) -> None:
    with op.batch_alter_table("check_rules") as batch:
        batch.drop_constraint("module", type_="check")
        batch.create_check_constraint("module", f"module in ({modules})")


def upgrade() -> None:
    """Allow the part and add the rule."""
    _allow_modules(MODULES_AFTER)
    row = {
        "code": CODE,
        "module": "opinion",
        "tier": 3,
        "default_severity": "suggestion",
        "blocking": False,
        "description": "An AI that looked at the finished ad finds that it works.",
    }
    op.bulk_insert(check_rules, [row])


def downgrade() -> None:
    """Remove the rule with what it found, and the part."""
    op.execute(sa.delete(findings).where(findings.c.rule_code == CODE))
    op.execute(sa.delete(check_rules).where(check_rules.c.code == CODE))
    _allow_modules(MODULES_BEFORE)
