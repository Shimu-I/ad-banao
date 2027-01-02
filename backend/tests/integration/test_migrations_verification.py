"""The P3-08 revisions (0045-0047): old reports become runs, the status comes from the view, and back."""

import json

import pytest
from sqlalchemy import func, inspect, select, text

from alembic import command
from app.db.models import Ad, AdApproval, AdStatus, CheckRule, VerificationFinding, VerificationRun
from app.db.session import make_engine, make_sessionmaker
from app.domain.check_rules import RULES
from tests.integration.test_migrations import LAST_WITH_OLD_COLUMNS, _config, db_url  # noqa: F401  (db_url is a fixture)

BEFORE = "0044"
DAY = "2026-01-01 00:00:00.000000"
TABLES = {"check_rules", "verification_runs", "verification_findings"}
OLD = (
    "select id, status, current_version_id, updated_at from ads order by id",
    "select id, ad_id, ad_version_id, content_hash, created_at from verification_reports order by id",
    "select id, report_id, module, result, severity, message, suggestion, evidence from verification_checks "
    "order by id",
)
STATUSES = ("draft", "needs_fix", "verified", "approved", "draft")


def _do(conn, statement, **values):
    conn.execute(text(statement), {"day": DAY} | values)


def _ads(conn, statuses):
    """One shop with an ad and its version 1 for each status."""
    _do(
        conn,
        "insert into users (email, display_name, language, created_at, updated_at) "
        "values ('rina@example.com', 'Rina', 'en', :day, :day)",
    )
    _do(conn, "insert into brands (user_id, name, fonts, created_at, updated_at) values (1, 'S', '[]', :day, :day)")
    _do(
        conn,
        "insert into products (brand_id, name, currency, created_at, updated_at) values (1, 'Oil', 'BDT', :day, :day)",
    )
    for number, status in enumerate(statuses, start=1):
        _do(
            conn,
            "insert into ads (product_id, headline, language, status, created_at, updated_at) "
            "values (1, 'Fresh', 'en', :status, :day, :day)",
            status=status,
        )
        _do(
            conn,
            "insert into ad_versions (workspace_id, ad_id, version_no, scene_schema_version, content_hash, "
            "copy_source, created_at) values (1, :ad, 1, 1, :hash, 'you', :day)",
            ad=number,
            hash=f"{number:064x}",
        )
        _do(conn, "update ads set current_version_id = :ad, updated_at = :day where id = :ad", ad=number)
        if status == "approved":
            _do(conn, "insert into ad_approvals (ad_version_id, approved_at) values (:ad, :day)", ad=number)


def _report(conn, ad, *checks, version=True):
    _do(
        conn,
        "insert into verification_reports (ad_id, ad_version_id, content_hash, created_at) "
        "values (:ad, :version, :hash, :day)",
        ad=ad,
        version=ad if version else None,
        hash=f"{ad:064x}" if version else "f" * 64,
    )
    for module, result, severity in checks:
        _do(
            conn,
            "insert into verification_checks (report_id, module, result, severity, message, suggestion, evidence) "
            "values ((select max(id) from verification_reports), :module, :result, :severity, 'why', 'do', :evidence)",
            module=module,
            result=result,
            severity=severity,
            evidence=json.dumps({"code": "x"}) if severity else "null",
        )


def _old_rows(engine):
    with engine.connect() as conn:
        return [[tuple(map(str, row)) for row in conn.execute(text(query))] for query in OLD]


def _five_ads(conn):
    good = [(module, "verified", None) for module in ("price", "claims", "brand", "integrity")]
    _ads(conn, STATUSES)
    _report(conn, 2, *good)
    _report(conn, 2, *good[1:], ("price", "issue_found", "critical"))
    _report(conn, 3, *good)
    _report(conn, 4, *good)
    _report(conn, 5, *good[1:], ("price", "cannot_verify", None))
    _report(conn, 1)  # no checks: nothing was verified
    _report(conn, 1, *good, version=False)  # of content that is gone


def _add_later_columns(engine):
    """The models also read columns of 0062 and 0065, which these ads cannot reach: they have no saved design (0053)."""
    with engine.begin() as conn:
        conn.execute(text("alter table verification_findings add column message_code varchar(50)"))
        conn.execute(text("alter table verification_findings add column message_values json"))
        conn.execute(text("alter table verification_findings add column fixed_by varchar(20)"))


@pytest.mark.tc("IT-DB-003", "IT-DB-007", "LINT-DB-012")
def test_old_reports_become_runs_and_go_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _five_ads(conn)
    before = _old_rows(engine)

    for revision in ("0045", "0046", "0047"):
        command.upgrade(config, revision)
        command.downgrade(config, "-1")
        assert _old_rows(engine) == before, revision
        command.upgrade(config, revision)
    command.upgrade(config, LAST_WITH_OLD_COLUMNS)
    _add_later_columns(engine)

    with make_sessionmaker(engine)() as session:
        ads = session.scalars(select(Ad).order_by(Ad.id)).all()
        assert [ad.status.value for ad in ads] == list(STATUSES)
        assert session.scalar(select(func.count()).select_from(CheckRule)) == 4  # the rules of that revision
        runs = session.scalars(select(VerificationRun).order_by(VerificationRun.id)).all()
        assert [(run.ad_version_id, run.outcome.value, len(run.findings)) for run in runs] == [
            (2, "verified", 4), (2, "issue_found", 4), (3, "verified", 4), (4, "verified", 4),
            (5, "cannot_verify", 4), (1, "cannot_verify", 0),
        ]  # fmt: skip
        assert {(run.ruleset_version, run.started_at.year, run.finished_at.year) for run in runs} == {(0, 2026, 2026)}
        worst = runs[1].findings[-1]
        assert (worst.rule.module.value, worst.severity.value, worst.message, worst.suggestion, worst.evidence) == (
            "price", "critical", "why", "do", {"code": "x"},
        )  # fmt: skip

    command.downgrade(config, BEFORE)
    assert _old_rows(engine) == before
    assert not TABLES & set(inspect(engine).get_table_names())
    command.upgrade(config, LAST_WITH_OLD_COLUMNS)
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_the_downgrade_gives_the_old_code_the_new_runs_and_statuses(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _five_ads(conn)
    command.upgrade(config, LAST_WITH_OLD_COLUMNS)
    before = _old_rows(engine)
    _add_later_columns(engine)
    with make_sessionmaker(engine)() as session:
        for version_id, outcome in ((1, "verified"), (3, "issue_found"), (4, "issue_found")):
            finding = VerificationFinding(rule_code=RULES[0].code, result=outcome, message="new")
            session.add(
                VerificationRun(ad_version_id=version_id, ruleset_version=1, outcome=outcome, findings=[finding])
            )
        session.query(AdApproval).delete()
        session.commit()

    command.downgrade(config, BEFORE)

    ads, reports, checks = _old_rows(engine)
    assert [ad[1] for ad in ads] == ["verified", "needs_fix", "needs_fix", "needs_fix", "draft"]
    assert [ad[3] for ad in ads] == [ad[3] for ad in before[0]]  # updated_at
    assert reports[: len(before[1])] == before[1]
    assert [row[1:4] for row in reports[len(before[1]) :]] == [(str(n), str(n), f"{n:064x}") for n in (1, 3, 4)]
    assert checks[: len(before[2])] == before[2]
    assert [row[1:4] for row in checks[len(before[2]) :]] == [
        (report[0], RULES[0].module, result)
        for report, result in zip(reports[len(before[1]) :], ("verified", "issue_found", "issue_found"), strict=True)
    ]
    with engine.begin() as conn:
        _report(conn, 1, ("price", "verified", None))  # the old code can go on
    command.upgrade(config, LAST_WITH_OLD_COLUMNS)
    with make_sessionmaker(engine)() as session:
        assert session.get_one(Ad, 1).status == AdStatus.VERIFIED
        assert session.scalar(select(func.count(VerificationRun.id))) == 10
        session.add(VerificationRun(ad_version_id=1, ruleset_version=1, outcome="issue_found"))
        session.commit()  # its number is free
        assert session.get_one(Ad, 1, populate_existing=True).status == AdStatus.NEEDS_FIX
    engine.dispose()


@pytest.mark.tc("IT-DB-003")
def test_the_backfill_of_runs_works_in_batches_and_can_run_again(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    command.upgrade(config, BEFORE)
    with engine.begin() as conn:
        _ads(conn, ["verified"])
        for _ in range(1001):  # one more than a batch
            _report(conn, 1, ("price", "verified", None))

    command.upgrade(config, "0046")
    command.stamp(config, "0045")
    command.upgrade(config, LAST_WITH_OLD_COLUMNS)

    with make_sessionmaker(engine)() as session:
        assert session.scalar(select(func.count(VerificationRun.id))) == 1001
        assert session.scalar(select(func.count(VerificationFinding.id))) == 1001
    command.downgrade(config, BEFORE)
    assert len(_old_rows(engine)[1]) == 1001
    engine.dispose()
