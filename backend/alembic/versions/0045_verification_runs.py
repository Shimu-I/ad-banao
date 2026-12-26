"""Check runs and their findings, and the rules they name (P3-08, ADR 0031).

Revision ID: 0045
Revises: 0044
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None

BIG_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
JSON_DOCUMENT = sa.JSON().with_variant(JSONB(), "postgresql")
MODULES = "'price', 'ocr', 'claims', 'brand', 'integrity', 'quality'"
RESULTS = "'verified', 'issue_found', 'cannot_verify'"
SEVERITIES = "'critical', 'warning', 'suggestion'"
TABLES = ("check_rules", "verification_runs", "verification_findings")
RULES = (
    ("price_matches", "price", "critical", "The price and unit on the ad are the product's price and unit."),
    (
        "claims_supported",
        "claims",
        "warning",
        "The words add no number, claim or contact detail that the product details do not support.",
    ),
    ("brand_name_matches", "brand", "warning", "The brand name on the ad is the brand's name."),
    ("photo_unchanged", "integrity", "critical", "The ad shows the product's own photo, stored unchanged."),
)


def upgrade() -> None:
    """Create the three tables, with the rules that are built today."""
    rules = op.create_table(
        "check_rules",
        sa.Column("code", sa.String(50), nullable=False),
        sa.Column("module", sa.String(20), nullable=False),
        sa.Column("tier", sa.SmallInteger(), nullable=False),
        sa.Column("default_severity", sa.String(20), nullable=False),
        sa.Column("blocking", sa.Boolean(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("code", name="pk_check_rules"),
        sa.CheckConstraint(f"module in ({MODULES})", name="module"),
        sa.CheckConstraint(f"default_severity in ({SEVERITIES})", name="default_severity"),
    )
    op.bulk_insert(
        rules,
        [
            {
                "code": code,
                "module": module,
                "tier": 1,
                "default_severity": severity,
                "blocking": True,
                "description": description,
            }
            for code, module, severity, description in RULES
        ],
    )
    op.create_table(
        "verification_runs",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("ad_version_id", BIG_ID, nullable=False),
        sa.Column("ruleset_version", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_verification_runs"),
        sa.CheckConstraint(f"outcome in ({RESULTS})", name="outcome"),
        sa.ForeignKeyConstraint(
            ["ad_version_id"],
            ["ad_versions.id"],
            name="fk_verification_runs_ad_version_id_ad_versions",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_verification_runs_ad_version_id_id", "verification_runs", ["ad_version_id", "id"])
    op.create_table(
        "verification_findings",
        sa.Column("id", BIG_ID, nullable=False),
        sa.Column("run_id", BIG_ID, nullable=False),
        sa.Column("rule_code", sa.String(50), nullable=False),
        sa.Column("result", sa.String(20), nullable=False),
        sa.Column("severity", sa.String(20), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("suggestion", sa.Text(), nullable=True),
        sa.Column("evidence", JSON_DOCUMENT, nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_verification_findings"),
        sa.CheckConstraint(f"result in ({RESULTS})", name="result"),
        sa.CheckConstraint(f"severity in ({SEVERITIES})", name="severity"),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["verification_runs.id"],
            name="fk_verification_findings_run_id_verification_runs",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["rule_code"],
            ["check_rules.code"],
            name="fk_verification_findings_rule_code_check_rules",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("ix_verification_findings_run_id", "verification_findings", ["run_id"])
    op.create_index("ix_verification_findings_rule_code", "verification_findings", ["rule_code"])
    if op.get_bind().dialect.name == "postgresql":
        for table in TABLES:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Drop them; the downgrade of 0046 put the runs back into the old tables."""
    for table in reversed(TABLES):
        op.drop_table(table)
