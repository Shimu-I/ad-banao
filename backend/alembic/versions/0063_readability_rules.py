"""Six rules about the readability of an ad (P6-02, ADR 0057).

A downgrade removes the findings of these rules; the outcome of each run stays as it was.

Revision ID: 0063
Revises: 0062
"""

import sqlalchemy as sa

from alembic import op

revision = "0063"
down_revision = "0062"
branch_labels = None
depends_on = None

RULES = (
    ("text_contrast", "critical", True, "The words stand out from what is behind them (WCAG 2.2)."),
    ("text_size", "suggestion", False, "The letters are big enough for the format."),
    ("calm_background", "suggestion", False, "The background behind the words is calm."),
    ("text_off_product", "warning", False, "No words cover the product."),
    ("safe_zone", "warning", False, "No words where the platform covers or cuts the picture."),
    ("text_share", "suggestion", False, "Words fill at most a fifth of the picture."),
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
    op.bulk_insert(
        check_rules,
        [
            {
                "code": code,
                "module": "quality",
                "tier": 1,
                "default_severity": severity,
                "blocking": blocking,
                "description": description,
            }
            for code, severity, blocking, description in RULES
        ],
    )


def downgrade() -> None:
    """Remove the rules and what they found."""
    codes = [rule[0] for rule in RULES]
    op.execute(sa.delete(findings).where(findings.c.rule_code.in_(codes)))
    op.execute(sa.delete(check_rules).where(check_rules.c.code.in_(codes)))
