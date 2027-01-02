"""Three rules about the facts of an ad: the discount, the last day of an offer, the logo (P6-03, ADR 0058).

A downgrade removes the findings of these rules; the outcome of each run stays as it was.

Revision ID: 0064
Revises: 0063
"""

import sqlalchemy as sa

from alembic import op

revision = "0064"
down_revision = "0063"
branch_labels = None
depends_on = None

RULES = (
    ("offer_maths", "price", "critical", True, "A discount in the words is the one between the two prices."),
    ("offer_running", "price", "critical", True, "The offer the ad was made for is not over."),
    ("logo_matches", "brand", "warning", False, "The logo on the ad is the brand's logo, stored unchanged."),
)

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
    """Add the rules."""
    names = ("code", "module", "default_severity", "blocking", "description")
    op.bulk_insert(check_rules, [{"tier": 1, **dict(zip(names, rule, strict=True))} for rule in RULES])


def downgrade() -> None:
    """Remove the rules and what they found."""
    codes = [rule[0] for rule in RULES]
    op.execute(sa.delete(findings).where(findings.c.rule_code.in_(codes)))
    op.execute(sa.delete(check_rules).where(check_rules.c.code.in_(codes)))
