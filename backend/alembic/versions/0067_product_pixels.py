"""The rule for the product in the finished picture (P6-08, ADR 0062).

A downgrade removes the findings of this rule; the outcome of each run stays as it was decided.

Revision ID: 0067
Revises: 0066
"""

import sqlalchemy as sa

from alembic import op

revision = "0067"
down_revision = "0066"
branch_labels = None
depends_on = None

CODE = "product_pixels"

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


def upgrade() -> None:
    """Add the rule."""
    row = {
        "code": CODE,
        "module": "integrity",
        "tier": 1,
        "default_severity": "critical",
        "blocking": True,
        "description": "The product in the finished picture looks like the product's photo.",
    }
    op.bulk_insert(check_rules, [row])


def downgrade() -> None:
    """Remove the rule and what it found."""
    op.execute(sa.delete(findings).where(findings.c.rule_code == CODE))
    op.execute(sa.delete(check_rules).where(check_rules.c.code == CODE))
