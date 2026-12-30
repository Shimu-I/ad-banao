"""Make a run of every report that says which version it checked (P3-08, ADR 0031).

A run keeps the number of its report and a finding that of its check, so this can run again and the order stays.
Reports of content that is gone (no version) have no run; they stay in the old table.

Revision ID: 0046
Revises: 0045
"""

import logging
from collections.abc import Iterator

import sqlalchemy as sa

from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None

BATCH = 1000

REPORTS = """SELECT id FROM verification_reports r WHERE id > :last AND ad_version_id IS NOT NULL
    AND NOT EXISTS (SELECT 1 FROM verification_runs x WHERE x.id = r.id) ORDER BY id LIMIT :size"""
RUNS = """INSERT INTO verification_runs (id, ad_version_id, ruleset_version, outcome, started_at, finished_at)
    SELECT r.id, r.ad_version_id, 0, CASE
        WHEN EXISTS (SELECT 1 FROM verification_checks c WHERE c.report_id = r.id AND c.result = 'issue_found')
            THEN 'issue_found'
        WHEN EXISTS (SELECT 1 FROM verification_checks c WHERE c.report_id = r.id AND c.result = 'cannot_verify')
            OR NOT EXISTS (SELECT 1 FROM verification_checks c WHERE c.report_id = r.id) THEN 'cannot_verify'
        ELSE 'verified' END, r.created_at, r.created_at
    FROM verification_reports r WHERE r.id BETWEEN :first AND :last AND r.ad_version_id IS NOT NULL
    AND NOT EXISTS (SELECT 1 FROM verification_runs x WHERE x.id = r.id)"""
# Every module that was ever checked has exactly one rule in 0045.
FINDINGS = """INSERT INTO verification_findings
        (id, run_id, rule_code, result, severity, message, suggestion, evidence)
    SELECT c.id, c.report_id, k.code, c.result, c.severity, c.message, c.suggestion, c.evidence
    FROM verification_checks c JOIN verification_runs x ON x.id = c.report_id JOIN check_rules k ON k.module = c.module
    WHERE c.report_id BETWEEN :first AND :last
    AND NOT EXISTS (SELECT 1 FROM verification_findings f WHERE f.id = c.id)"""

ALL_RUNS = "SELECT id FROM verification_runs WHERE id > :last ORDER BY id LIMIT :size"
# A run made since the upgrade gets a new number, because a report without a version may already have its own.
# Only reports up to :report count as the origin of a run: those above were added here.
BACK_REPORTS = """INSERT INTO verification_reports (id, ad_id, ad_version_id, content_hash, created_at)
    SELECT :report + x.id, v.ad_id, v.id, v.content_hash, x.finished_at
    FROM verification_runs x JOIN ad_versions v ON v.id = x.ad_version_id
    WHERE x.id BETWEEN :first AND :last AND NOT EXISTS (SELECT 1 FROM verification_reports r
        WHERE r.id = x.id AND r.id <= :report AND r.ad_version_id = x.ad_version_id)"""
BACK_CHECKS = """INSERT INTO verification_checks
        (id, report_id, module, result, severity, message, suggestion, evidence)
    SELECT :check + f.id, :report + x.id, k.module, f.result, f.severity, f.message, f.suggestion, f.evidence
    FROM verification_findings f JOIN verification_runs x ON x.id = f.run_id JOIN check_rules k ON k.code = f.rule_code
    WHERE x.id BETWEEN :first AND :last AND NOT EXISTS (SELECT 1 FROM verification_reports r
        WHERE r.id = x.id AND r.id <= :report AND r.ad_version_id = x.ad_version_id)"""
ALL_ADS = "SELECT id FROM ads WHERE id > :last AND current_version_id IS NOT NULL ORDER BY id LIMIT :size"
BACK_STATUS = """UPDATE ads SET status = CASE
        WHEN EXISTS (SELECT 1 FROM ad_approvals p WHERE p.ad_version_id = ads.current_version_id) THEN 'approved'
        ELSE coalesce((SELECT CASE x.outcome WHEN 'verified' THEN 'verified' WHEN 'issue_found' THEN 'needs_fix'
                ELSE 'draft' END
            FROM verification_runs x WHERE x.ad_version_id = ads.current_version_id ORDER BY x.id DESC LIMIT 1),
            'draft')
        END
    WHERE current_version_id IS NOT NULL AND id BETWEEN :first AND :last"""

log = logging.getLogger("alembic.runtime.migration")


def _batches(connection: sa.Connection, query: str) -> Iterator[dict[str, int]]:
    last = 0
    while ids := connection.execute(sa.text(query), {"last": last, "size": BATCH}).scalars().all():
        yield {"first": ids[0], "last": ids[-1]}
        last = ids[-1]


def _highest(connection: sa.Connection, table: str) -> int:
    return connection.scalar(sa.select(sa.func.coalesce(sa.func.max(sa.column("id")), 0)).select_from(sa.table(table)))


def _number_on_from(connection: sa.Connection, table: str, highest: int) -> None:
    """PostgreSQL does not notice numbers that an INSERT gave itself."""
    if connection.dialect.name == "postgresql":
        connection.execute(
            sa.text("SELECT setval(pg_get_serial_sequence(:table, 'id'), :next, false)"),
            {"table": table, "next": highest + 1},
        )


def _updated_at_trigger(connection: sa.Connection, state: str) -> None:
    """Writing the same status in another place is not a change of the ad, so updated_at must stay."""
    if connection.dialect.name == "postgresql":
        op.execute(f"ALTER TABLE ads {state} TRIGGER trg_ads_set_updated_at")


def upgrade() -> None:
    """Copy the reports and their checks; the old tables stay as they are."""
    connection = op.get_bind()
    for limits in _batches(connection, REPORTS):
        connection.execute(sa.text(RUNS), limits)
        connection.execute(sa.text(FINDINGS), limits)
        log.info("verification runs: reports %s to %s done", limits["first"], limits["last"])
    without = connection.execute(sa.text("SELECT count(*) FROM verification_reports WHERE ad_version_id IS NULL"))
    log.info("verification runs: %s reports of content that is gone left out", without.scalar_one())
    for table in ("verification_runs", "verification_findings"):
        _number_on_from(connection, table, _highest(connection, table))


def downgrade() -> None:
    """Give the old tables the runs made since, and the ads their status; then empty the new tables."""
    connection = op.get_bind()
    top = {
        "report": _highest(connection, "verification_reports"),
        "check": _highest(connection, "verification_checks"),
    }
    for limits in _batches(connection, ALL_RUNS):
        reports = {"report": top["report"], **limits}
        connection.execute(sa.text(BACK_REPORTS), reports)
        connection.execute(sa.text(BACK_CHECKS), {**reports, "check": top["check"]})
    for table in ("verification_reports", "verification_checks"):
        _number_on_from(connection, table, _highest(connection, table))
    _updated_at_trigger(connection, "DISABLE")
    for limits in _batches(connection, ALL_ADS):
        connection.execute(sa.text(BACK_STATUS), limits)
    _updated_at_trigger(connection, "ENABLE")
    op.execute("DELETE FROM verification_findings")
    op.execute("DELETE FROM verification_runs")
