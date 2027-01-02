"""The rule for reading the words back out of the picture (P6-05, ADR 0060).

A downgrade removes the findings of this rule; it is advice, so the outcome of each run is the same without them.

Revision ID: 0066
Revises: 0065
"""

import sqlalchemy as sa

from alembic import op

revision = "0066"
down_revision = "0065"
branch_labels = None
depends_on = None

CODE = "words_read_back"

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
        "module": "ocr",
        "tier": 2,
        "default_severity": "suggestion",
        "blocking": False,
        "description": "A reader finds the ad's words in the finished picture.",
    }
    op.bulk_insert(check_rules, [row])


def downgrade() -> None:
    """Remove the rule and what it found."""
    op.execute(sa.delete(findings).where(findings.c.rule_code == CODE))
    op.execute(sa.delete(check_rules).where(check_rules.c.code == CODE))
