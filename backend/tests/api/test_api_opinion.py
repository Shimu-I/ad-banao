"""An AI's opinion on a finished ad: asked for by the seller, kept with the version, advice only (P6-12).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (API-VER-012 to 014, IT-DB-030).
"""

from dataclasses import replace

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.ai.router import AiRouter, AiTask
from app.db.models import CheckRule, VerificationRun
from app.db.session import make_engine
from app.domain.generation import QuotaReachedError
from tests.integration.test_migrations import _config, db_url  # noqa: F401
from tests.unit.test_ai_critic import Critic, _reply

ADS = "/api/v1/ads"
RULE = "ai_opinion"
ASKED = ["focal_point", "clutter"]  # an ad without a brief, of a brand without a tone


@pytest.fixture
def critic(api_app):
    """Installs a stand-in with these replies; without replies nobody is set up."""

    def install(*replies):
        found = Critic(*replies)
        chains = {AiTask.CRITIQUE: [found]} if replies else {}
        api_app.state.resources = replace(api_app.state.resources, ai_router=AiRouter(chains, {}))
        return found

    return install


def _ad(user):
    answer = user.client.post(f"/api/v1/products/{user.product['id']}/ads", json={})
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


def _verify(user, ad_id):
    return user.client.post(f"{ADS}/{ad_id}/verify").json()


def _ask(user, ad_id, version=1, **headers):
    return user.client.post(f"{ADS}/{ad_id}/versions/{version}/opinion", headers=headers)


def _opinion(report):
    return {one["code"]: one["result"] for one in report["checks"] if one["rule"] == RULE}


def test_a_low_score_is_added_as_advice_and_keeps_the_approval(user_a, critic, db_session):
    critic(_reply(clutter={"score": 1}))
    ad_id = _ad(user_a)
    before = _verify(user_a, ad_id)
    assert user_a.client.post(f"{ADS}/{ad_id}/approve").status_code == 200

    answer = _ask(user_a, ad_id)

    assert answer.status_code == 200, answer.text
    report = answer.json()
    assert _opinion(report) == {"focal_point_ok": "verified", "clutter_low": "issue_found"}
    assert report["result"] == "verified"
    assert [one for one in report["checks"] if one["rule"] != RULE] == before["checks"]
    assert user_a.client.get(f"{ADS}/{ad_id}").json()["approved"] is True
    assert user_a.client.get(f"{ADS}/{ad_id}/verification").json()["checks"] == report["checks"]
    assert db_session.scalar(select(func.count()).select_from(VerificationRun)) == 1


def test_a_good_opinion_does_not_make_a_wrong_ad_right(user_a, critic):
    critic(_reply(score=5))
    ad_id = _ad(user_a)
    user_a.client.patch(f"/api/v1/products/{user_a.product['id']}", json={"price": "999"})
    _verify(user_a, ad_id)

    assert _ask(user_a, ad_id).json()["result"] == "issue_found"
    assert user_a.client.post(f"{ADS}/{ad_id}/approve").status_code == 409


def test_one_version_is_asked_about_once_and_an_edit_drops_the_opinion(user_a, critic):
    asked = critic(_reply()).asked
    ad_id = _ad(user_a)
    _verify(user_a, ad_id)
    first = _ask(user_a, ad_id).json()

    assert _ask(user_a, ad_id).json() == first
    assert _opinion(_verify(user_a, ad_id)) == _opinion(first)
    assert len(asked) == 1

    user_a.client.patch(f"{ADS}/{ad_id}", json={"tagline": "Pressed this week"})
    assert _opinion(_verify(user_a, ad_id)) == {}


def test_reading_the_words_keeps_the_opinion(user_a, critic):
    critic(_reply())
    ad_id = _ad(user_a)
    _verify(user_a, ad_id)
    opinion = _opinion(_ask(user_a, ad_id).json())

    read = {"words": [{"piece": "headline", "text": "x"}]}
    report = user_a.client.post(f"{ADS}/{ad_id}/versions/1/findings", json=read).json()

    assert _opinion(report) == opinion


@pytest.mark.parametrize("replies", [(), (QuotaReachedError("429"),), ("no", "no")])
def test_without_an_answer_nothing_changes(user_a, critic, replies):
    critic(*replies)
    ad_id = _ad(user_a)
    before = _verify(user_a, ad_id)

    answer = _ask(user_a, ad_id)

    assert answer.status_code == 503
    assert answer.json()["error"]["words"]["code"] in ("ad.ai_opinion_off", "ad.ai_no_opinion")
    assert user_a.client.get(f"{ADS}/{ad_id}/verification").json() == before


def test_it_needs_the_version_that_is_shown_and_its_check(user_a, user_b, critic):
    asked = critic(_reply()).asked
    ad_id = _ad(user_a)
    assert _ask(user_a, ad_id).status_code == 409  # not checked yet
    _verify(user_a, ad_id)
    assert _ask(user_a, ad_id, version=2).status_code == 409
    assert _ask(user_b, ad_id).status_code == 404
    assert asked == []


def test_an_ad_that_changed_meanwhile_gets_no_opinion(user_a, critic):
    ad_id = None

    class Slow(Critic):
        def complete_with_image(self, prompt, image):
            user_a.client.patch(f"{ADS}/{ad_id}", json={"tagline": "Pressed this week"})
            return super().complete_with_image(prompt, image)

    found = critic(_reply())
    found.__class__ = Slow
    ad_id = _ad(user_a)
    _verify(user_a, ad_id)

    assert _ask(user_a, ad_id).status_code == 409
    assert _opinion(_verify(user_a, ad_id)) == {}


def test_it_can_be_a_job(user_a, user_b, critic):
    critic(_reply())
    ad_id = _ad(user_a)
    _verify(user_a, ad_id)

    accepted = _ask(user_a, ad_id, Prefer="respond-async")

    assert accepted.status_code == 202, accepted.text
    job = user_a.client.get(accepted.headers["Location"]).json()
    assert (job["kind"], job["status"], job["result"]["ad_id"]) == ("ad.opinion", "succeeded", ad_id)
    assert set(_opinion(user_a.client.get(f"{ADS}/{ad_id}/verification").json())) == {f"{one}_ok" for one in ASKED}
    assert _ask(user_b, ad_id, Prefer="respond-async").status_code == 404


def test_an_ad_from_a_brief_is_judged_for_its_buyers(user_a, critic):
    found = critic(_reply())
    brief = {"product_id": user_a.product["id"], "goal": "sell_now", "segment": "family_shoppers"}
    brief_id = user_a.client.post("/api/v1/briefs", json=brief).json()["id"]
    design = user_a.client.post(f"/api/v1/briefs/{brief_id}/variants").json()
    ad_id = user_a.client.post(f"/api/v1/designs/{design['id']}/variants/1/pick").json()["id"]
    _verify(user_a, ad_id)

    report = _ask(user_a, ad_id).json()

    assert set(_opinion(report)) == {f"{one}_ok" for one in ("tone_fit", "focal_point", "clutter", "audience_fit")}
    assert "amil" in found.asked[0][0]  # the group, by its name


def test_the_page_learns_whether_it_can_ask(user_a, critic, api_app, monkeypatch):
    critic(_reply())
    ad_id = _ad(user_a)
    assert _verify(user_a, ad_id)["can_ask_ai"] is False  # no service has a key
    monkeypatch.setattr(api_app.state.settings.ai, "gemini_api_key", "x")

    assert _verify(user_a, ad_id)["can_ask_ai"] is True
    assert _ask(user_a, ad_id).json()["can_ask_ai"] is False
    assert _verify(user_a, ad_id)["can_ask_ai"] is False


def test_the_rule_comes_goes_and_comes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for move, revision, there in (
        (command.upgrade, "0070", True),
        (command.downgrade, "0069", False),
        (command.upgrade, "0070", True),
    ):
        move(config, revision)
        with engine.connect() as connection:
            assert (RULE in set(connection.scalars(select(CheckRule.code)))) is there
    wrong = text(
        "INSERT INTO check_rules (code, module, tier, default_severity, blocking, description) "
        "VALUES ('x', 'weather', 3, 'suggestion', false, 'x')"
    )
    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(wrong)
    engine.dispose()
