"""The rule engine with the database: the catalogue decides, and findings keep the code of their message (P6-01)."""

import pytest
from sqlalchemy import inspect, select, update

from alembic import command
from app.db.models import Ad, CheckRule, VerificationFinding, VerificationRun
from app.db.session import make_engine
from app.domain.check_rules import RULES
from app.repositories import CheckRuleRepository
from app.verification.rules import RuleMissingError
from tests.api.test_api_ad_versions import ADS, _ad
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)


def _check(user, ad_id):
    return user.client.post(f"{ADS}/{ad_id}/verify")


def _rename_brand(session, ad_id):
    session.get_one(Ad, ad_id).product.brand.name = "Other"
    session.commit()


def test_the_catalogue_is_read_from_the_database(db_session):
    assert sorted(CheckRuleRepository(db_session).definitions(), key=lambda one: one.code) == sorted(
        RULES, key=lambda one: one.code
    )


def test_a_finding_keeps_its_rule_code_and_values(user_a, db_session):
    ad_id = _ad(user_a)
    _rename_brand(db_session, ad_id)

    answer = _check(user_a, ad_id).json()

    brand = next(one for one in answer["checks"] if one["module"] == "brand")
    assert (brand["rule"], brand["code"], brand["values"]["brand"]) == ("brand_name_matches", "brand_differs", "Other")
    row = db_session.scalars(select(VerificationFinding).filter_by(rule_code="brand_name_matches")).one()
    assert (row.message_code, row.message_values) == (brand["code"], brand["values"])
    assert user_a.client.get(f"{ADS}/{ad_id}/verification").json()["checks"] == answer["checks"]


def test_a_rule_that_only_advises_does_not_stop_the_approval(user_a, db_session):
    ad_id = _ad(user_a)
    _rename_brand(db_session, ad_id)
    assert _check(user_a, ad_id).json()["result"] == "issue_found"
    assert user_a.client.post(f"{ADS}/{ad_id}/approve").status_code == 409

    db_session.execute(update(CheckRule).where(CheckRule.code == "brand_name_matches").values(blocking=False))
    db_session.commit()
    try:
        answer = _check(user_a, ad_id).json()
        approved = user_a.client.post(f"{ADS}/{ad_id}/approve")
    finally:
        db_session.execute(update(CheckRule).where(CheckRule.code == "brand_name_matches").values(blocking=True))
        db_session.commit()

    assert answer["result"] == "verified"
    assert "issue_found" in {one["result"] for one in answer["checks"]}
    assert approved.status_code == 200, approved.text


def test_nothing_is_stored_when_a_rule_has_no_row(user_a, db_session, monkeypatch):
    ad_id = _ad(user_a)
    monkeypatch.setattr(CheckRuleRepository, "definitions", lambda self: RULES[1:])

    with pytest.raises(RuleMissingError):
        _check(user_a, ad_id)

    assert db_session.scalars(select(VerificationRun.id)).all() == []


def test_a_finding_from_before_has_no_code(user_a, db_session):
    ad_id = _ad(user_a)
    _check(user_a, ad_id)
    db_session.execute(update(VerificationFinding).values(message_code=None, message_values=None))
    db_session.commit()

    checks = user_a.client.get(f"{ADS}/{ad_id}/verification").json()["checks"]

    assert {(one["code"], one["values"]) for one in checks} == {(None, None)}
    assert all(one["message"] for one in checks)


def test_the_columns_come_go_and_come_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for move, revision, there in (
        (command.upgrade, "0061", False),
        (command.upgrade, "0062", True),
        (command.downgrade, "0061", False),
        (command.upgrade, "head", True),
    ):
        move(config, revision)
        columns = {one["name"] for one in inspect(engine).get_columns("verification_findings")}
        assert ({"message_code", "message_values"} <= columns) is there
    engine.dispose()
