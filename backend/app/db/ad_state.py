"""The view v_ad_state, the only source of an ad's status, and the rows of check_rules (P3-08, ADR 0031).

The status is worked out from the current version's approval and latest check run, so it cannot disagree with them.

Migrations import the view from here. Changing it therefore changes old revisions too: add a new statement under a new
name instead. SQLite refuses to rebuild a table (`batch_alter_table`) that a view reads: drop the view first and create
it again afterwards.
"""

from sqlalchemy import BigInteger, MetaData, String, Table, column, insert, select, table
from sqlalchemy.engine import Connection

from app.domain.check_rules import RULES

AD_STATE = table("v_ad_state", column("ad_id", BigInteger), column("state", String))
"""The view for queries. It is not in the metadata, where create_all would take it for a table."""

_SELECT = """
SELECT a.id AS ad_id, a.current_version_id, CASE
    WHEN EXISTS (SELECT 1 FROM ad_approvals p WHERE p.ad_version_id = a.current_version_id) THEN 'approved'
    ELSE coalesce((
        SELECT CASE r.outcome WHEN 'verified' THEN 'verified' WHEN 'issue_found' THEN 'needs_fix' ELSE 'draft' END
        FROM verification_runs r WHERE r.ad_version_id = a.current_version_id ORDER BY r.id DESC LIMIT 1
    ), 'draft')
END AS state
FROM ads a
"""


def create_ad_state_view(connection: Connection) -> None:
    """Create the view. On PostgreSQL it asks with the reader's rights, else it would get around row-level security."""
    options = " WITH (security_invoker = true)" if connection.dialect.name == "postgresql" else ""
    connection.exec_driver_sql(f"CREATE VIEW v_ad_state{options} AS {_SELECT}")


def drop_ad_state_view(connection: Connection) -> None:
    """Remove the view."""
    connection.exec_driver_sql("DROP VIEW IF EXISTS v_ad_state")


def add_ad_state(target: MetaData, connection: Connection, tables: list[Table], **options: object) -> None:
    """After `create_all`: add the view and the rules the migrations would have added."""
    made = {one.name: one for one in tables}
    if "check_rules" in made:
        rows = [
            {
                "code": rule.code,
                "module": rule.module,
                "tier": rule.tier,
                "default_severity": rule.severity,
                "blocking": rule.blocking,
                "description": rule.description,
            }
            for rule in RULES
        ]
        rules = made["check_rules"]
        if connection.scalar(select(rules.c.code).limit(1)) is None:
            connection.execute(insert(rules), rows)
    if "ads" in made:
        create_ad_state_view(connection)


def remove_ad_state(target: MetaData, connection: Connection, tables: list[Table], **options: object) -> None:
    """Before `drop_all`: PostgreSQL drops no table that a view still reads."""
    drop_ad_state_view(connection)
