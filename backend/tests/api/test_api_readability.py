"""The readability rules through the API: what blocks an approval and what only advises (P6-02)."""

import pytest
from sqlalchemy import select

from alembic import command
from app.db.models import CheckRule
from app.db.session import make_engine, make_sessionmaker
from app.domain.ads import SceneError
from app.domain.check_rules import RULES
from tests.api.test_api_ad_versions import ADS, _ad, _approve, _edit
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)

FOREST = "#1d4a37"


def _checks(user, ad_id):
    answer = user.client.post(f"{ADS}/{ad_id}/verify").json()
    return answer["result"], {one["rule"]: one for one in answer["checks"]}


@pytest.mark.tc("API-APPR-004")
def test_words_nobody_can_read_stop_the_approval_and_the_answer_names_the_rule(user_a):
    ad_id = _ad(user_a, template="forest")
    _edit(user_a, ad_id, layout={"headline": {"color": FOREST}})

    result, checks = _checks(user_a, ad_id)
    refused = user_a.client.post(f"{ADS}/{ad_id}/approve")

    assert result == "issue_found"
    assert checks["text_contrast"]["values"] == {"pieces": ["headline"]}
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "not_verified"
    assert refused.json()["error"]["details"] == {"rules": ["text_contrast"]}

    _edit(user_a, ad_id, layout={"headline": {"color": "#ffffff"}})
    _approve(user_a, ad_id)


def test_a_version_that_was_not_checked_names_no_rule(user_a):
    refused = user_a.client.post(f"{ADS}/{_ad(user_a)}/approve")

    assert refused.json()["error"]["details"] == {"rules": []}


def test_advice_is_shown_and_the_ad_can_be_approved(user_a):
    ad_id = _ad(user_a, size="story")

    result, checks = _checks(user_a, ad_id)

    assert result == "verified"
    assert (checks["safe_zone"]["result"], checks["safe_zone"]["severity"]) == ("issue_found", "warning")
    assert "button" in checks["safe_zone"]["values"]["pieces"]
    _approve(user_a, ad_id)


def test_an_ad_that_cannot_be_drawn_is_not_verified(user_a, monkeypatch):
    def gone(*_):
        raise SceneError("gone")

    ad_id = _ad(user_a)
    monkeypatch.setattr("app.services.ads.measure_scene", gone)

    result, checks = _checks(user_a, ad_id)

    assert (result, checks["text_contrast"]["code"]) == ("cannot_verify", "picture_unknown")
    assert user_a.client.post(f"{ADS}/{ad_id}/approve").json()["error"]["details"] == {"rules": ["text_contrast"]}


def test_the_rules_come_go_and_come_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for move, revision, number in (
        (command.upgrade, "0062", 4),
        (command.upgrade, "0063", 10),
        (command.downgrade, "0062", 4),
        (command.upgrade, "0063", 10),
    ):
        move(config, revision)
        with make_sessionmaker(engine)() as session:
            stored = session.scalars(select(CheckRule)).all()
            assert len(stored) == number
    with make_sessionmaker(engine)() as session:
        known = {one.code: one for one in RULES}
        for row in session.scalars(select(CheckRule)):
            rule = known[row.code]
            assert (row.module.value, row.default_severity.value, row.blocking, row.description) == (
                rule.module, rule.severity, rule.blocking, rule.description,
            )  # fmt: skip
    engine.dispose()
