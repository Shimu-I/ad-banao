"""Check runs and v_ad_state, the only source of an ad's status (P3-08)."""

import pytest
from sqlalchemy import insert, select, text
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    Ad,
    AdApproval,
    AdStatus,
    CheckModule,
    CheckResult,
    CheckRule,
    Severity,
    VerificationFinding,
    VerificationRun,
)
from app.domain.check_rules import RULES, RULESET_VERSION, rule_for
from app.services.ad_versions import VersionContent, add_version


def _run(session, version_id, outcome="verified"):
    run = VerificationRun(ad_version_id=version_id, ruleset_version=RULESET_VERSION, outcome=outcome)
    session.add(run)
    session.flush()
    return run


def _state(session, ad):
    row = session.execute(text("select current_version_id, state from v_ad_state where ad_id = :ad"), {"ad": ad.id})
    current, state = row.one()
    assert current == ad.current_version_id
    session.refresh(ad)
    assert ad.status == AdStatus(state)  # the model reads the view
    return state


def _edit(session, ad):
    add_version(ad, ad.product.brand.user_id, VersionContent(None, "b" * 64, None, None))
    session.commit()


@pytest.mark.tc("IT-DB-007")
@pytest.mark.parametrize(
    ("outcomes", "approved", "state"),
    [
        ([], False, "draft"),
        (["cannot_verify"], False, "draft"),
        (["issue_found"], False, "needs_fix"),
        (["verified"], False, "verified"),
        (["verified"], True, "approved"),
        (["issue_found", "verified"], False, "verified"),  # the latest run counts
        (["verified", "issue_found"], False, "needs_fix"),
        (["verified", "cannot_verify"], False, "draft"),
    ],
)
def test_the_state_follows_the_runs_and_the_approval(db_session, model_factories, outcomes, approved, state):
    ad = model_factories.AdFactory.create_sync()
    for outcome in outcomes:
        _run(db_session, ad.current_version_id, outcome)
    if approved:
        db_session.add(AdApproval(ad_version_id=ad.current_version_id))
    db_session.flush()

    assert _state(db_session, ad) == state


@pytest.mark.tc("IT-DB-007")
def test_a_new_version_is_a_draft_whatever_the_earlier_one_was(db_session, model_factories):
    ad = model_factories.AdFactory.create_sync()
    _run(db_session, ad.current_version_id)
    db_session.add(AdApproval(ad_version_id=ad.current_version_id))
    db_session.flush()
    first = ad.current_version_id
    assert _state(db_session, ad) == "approved"

    _edit(db_session, ad)
    assert _state(db_session, ad) == "draft"

    _run(db_session, first, "issue_found")  # says nothing about the current version
    assert _state(db_session, ad) == "draft"


@pytest.mark.tc("IT-DB-007")
def test_the_old_status_column_has_no_say(db_session, model_factories):
    ad = model_factories.AdFactory.create_sync()
    db_session.execute(text("update ads set status = 'approved' where id = :ad"), {"ad": ad.id})

    assert _state(db_session, ad) == "draft"
    assert db_session.scalars(select(Ad.id).where(Ad.status == AdStatus.APPROVED)).all() == []


@pytest.mark.tc("IT-DB-007")
def test_the_view_asks_with_the_rights_of_the_reader(db_session):
    """Otherwise it would show every workspace's ads to the public roles that row-level security keeps out."""
    if db_session.bind.dialect.name != "postgresql":
        pytest.skip("only PostgreSQL has row-level security")
    options = db_session.scalar(text("select reloptions from pg_class where relname = 'v_ad_state'"))
    assert options == ["security_invoker=true"]


@pytest.mark.tc("IT-DB-005")
def test_the_database_refuses_what_a_run_cannot_be(db_session, model_factories):
    version_id = model_factories.AdFactory.create_sync().current_version_id
    run = _run(db_session, version_id)
    good = {"run_id": run.id, "rule_code": rule_for("price").code, "result": "verified", "message": "ok"}
    rows = [
        (VerificationRun, {"ad_version_id": version_id, "ruleset_version": 1, "outcome": "fine"}),
        (VerificationRun, {"ad_version_id": 0, "ruleset_version": 1, "outcome": "verified"}),
        (VerificationFinding, {**good, "result": "fine"}),
        (VerificationFinding, {**good, "severity": "huge"}),
        (VerificationFinding, {**good, "rule_code": "no_such_rule"}),
    ]
    for model, values in rows:
        with pytest.raises(IntegrityError), db_session.begin_nested():
            db_session.execute(insert(model.__table__).values(values))
    db_session.execute(insert(VerificationFinding.__table__).values(good))


@pytest.mark.tc("IT-DB-007")
def test_every_rule_of_the_code_is_in_the_database(db_session):
    stored = db_session.scalars(select(CheckRule)).all()

    assert {
        (one.code, one.module, one.tier, one.default_severity, one.blocking, one.description) for one in stored
    } == {
        (one.code, CheckModule(one.module), one.tier, Severity(one.severity), one.blocking, one.description)
        for one in RULES
    }


@pytest.mark.tc("IT-DB-007")
def test_deleting_an_ad_takes_its_runs_along(db_session, model_factories):
    ad = model_factories.AdFactory.create_sync()
    run = _run(db_session, ad.current_version_id)
    run.findings.append(
        VerificationFinding(rule_code=rule_for("price").code, result=CheckResult.VERIFIED, message="ok")
    )
    db_session.commit()

    db_session.delete(ad)
    db_session.commit()

    assert db_session.scalars(select(VerificationRun.id)).all() == []
    assert db_session.scalars(select(VerificationFinding.id)).all() == []
