"""The browser reads the words of the picture, the server judges what it read (P6-05)."""

import pytest
from sqlalchemy import func, select

from alembic import command
from app.db.models import CheckRule, VerificationRun
from app.db.session import make_engine
from tests.integration.test_migrations import _config, db_url  # noqa: F401

ADS = "/api/v1/ads"
RULE = "words_read_back"


def _ad(user, **choices):
    answer = user.client.post(f"/api/v1/products/{user.product['id']}/ads", json=choices)
    assert answer.status_code == 201, answer.text
    return answer.json()["id"]


def _verify(user, ad_id):
    return user.client.post(f"{ADS}/{ad_id}/verify").json()


def _words(user, ad_id):
    answer = user.client.get(f"{ADS}/{ad_id}/words")
    assert answer.status_code == 200, answer.text
    return answer.json()


def _texts(user, ad_id):
    ad = user.client.get(f"{ADS}/{ad_id}").json()
    return {"headline": ad["headline"], "tagline": ad["tagline"], "button": ad["cta"], "price": "285"}


def _send(user, ad_id, read, version=1):
    words = [{"piece": piece, "text": text} for piece, text in read.items()]
    return user.client.post(f"{ADS}/{ad_id}/versions/{version}/findings", json={"words": words})


def _reading(report):
    return [one for one in report["checks"] if one["rule"] == RULE]


def test_the_browser_learns_where_to_look_but_not_what_it_should_find(user_a):
    ad_id = _ad(user_a)

    found = _words(user_a, ad_id)

    assert found["version_no"] == 1
    assert {one["piece"] for one in found["words"]} == {"headline", "tagline", "price", "button"}
    for one in found["words"]:
        assert set(one) == {"piece", "languages", "left", "top", "width", "height"}
        assert one["languages"] == ["en"]
        assert 0 <= one["left"] < one["left"] + one["width"] <= 100
        assert 0 <= one["top"] < one["top"] + one["height"] <= 100


def test_a_right_reading_is_added_to_the_check(user_a, db_session):
    ad_id = _ad(user_a)
    before = _verify(user_a, ad_id)
    assert before["not_checked"]

    answer = _send(user_a, ad_id, _texts(user_a, ad_id))

    assert answer.status_code == 200, answer.text
    report = answer.json()
    (found,) = _reading(report)
    assert (found["module"], found["result"]) == ("ocr", "verified")
    assert (report["result"], report["current"], report["not_checked"]) == ("verified", True, [])
    assert [one for one in report["checks"] if one["rule"] != RULE] == before["checks"]
    assert user_a.client.get(f"{ADS}/{ad_id}/verification").json() == report
    assert db_session.scalar(select(func.count()).select_from(VerificationRun)) == 1


def test_a_second_reading_takes_the_place_of_the_first(user_a):
    ad_id = _ad(user_a)
    _verify(user_a, ad_id)
    _send(user_a, ad_id, {"headline": "something else"})

    (found,) = _reading(_send(user_a, ad_id, _texts(user_a, ad_id)).json())

    assert found["result"] == "verified"


def test_a_bad_reading_is_advice_and_keeps_the_approval(user_a):
    ad_id = _ad(user_a)
    _verify(user_a, ad_id)
    assert user_a.client.post(f"{ADS}/{ad_id}/approve").status_code == 200

    report = _send(user_a, ad_id, {"headline": "something else"}).json()

    (found,) = _reading(report)
    assert (found["result"], found["severity"]) == ("issue_found", "suggestion")
    assert report["result"] == "verified"
    assert user_a.client.get(f"{ADS}/{ad_id}").json()["approved"] is True


def test_a_good_reading_does_not_make_a_wrong_ad_right(user_a):
    ad_id = _ad(user_a)
    assert user_a.client.patch(f"/api/v1/products/{user_a.product['id']}", json={"price": "999"}).status_code == 200
    _verify(user_a, ad_id)

    report = _send(user_a, ad_id, _texts(user_a, ad_id)).json()

    assert _reading(report)[0]["result"] == "verified"
    assert report["result"] == "issue_found"
    assert user_a.client.post(f"{ADS}/{ad_id}/approve").status_code == 409


def test_checking_the_same_version_again_keeps_the_reading_and_an_edit_drops_it(user_a):
    ad_id = _ad(user_a)
    _verify(user_a, ad_id)
    first = _send(user_a, ad_id, _texts(user_a, ad_id)).json()

    again = _verify(user_a, ad_id)
    assert _reading(again) == _reading(first)
    assert again["not_checked"] == []

    assert user_a.client.patch(f"{ADS}/{ad_id}", json={"tagline": "Pressed this week"}).status_code == 200
    edited = _verify(user_a, ad_id)
    assert _reading(edited) == []
    assert edited["not_checked"]


def test_a_reading_needs_the_version_that_is_shown_and_its_check(user_a):
    ad_id = _ad(user_a)
    read = _texts(user_a, ad_id)
    assert _send(user_a, ad_id, read).status_code == 409  # not checked yet

    _verify(user_a, ad_id)
    assert user_a.client.patch(f"{ADS}/{ad_id}", json={"tagline": "Pressed this week"}).status_code == 200
    assert _send(user_a, ad_id, read).status_code == 409  # version 2 is shown now
    assert _send(user_a, ad_id, read, version=2).status_code == 409  # version 2 was not checked
    assert _send(user_a, ad_id, read, version=9).status_code == 409


@pytest.mark.parametrize(
    "words",
    [
        [{"piece": "brand", "text": "x"}],  # no such piece on this ad
        [{"piece": "headline", "text": "a"}, {"piece": "headline", "text": "b"}],
        [{"piece": "headline", "text": "a" * 2001}],
        [{"piece": "headline"}],
        [{"piece": "headline", "text": "a", "result": "verified"}],  # the browser does not judge
        [{"piece": "headline", "text": "a"}] * 21,
    ],
)
def test_a_wrong_reading_is_refused(user_a, words):
    ad_id = _ad(user_a)
    _verify(user_a, ad_id)

    answer = user_a.client.post(f"{ADS}/{ad_id}/versions/1/findings", json={"words": words})

    assert answer.status_code == 422
    assert _reading(user_a.client.get(f"{ADS}/{ad_id}/verification").json()) == []


def test_an_ad_of_another_workspace_does_not_exist(user_a, user_b):
    ad_id = _ad(user_a)
    _verify(user_a, ad_id)

    assert user_b.client.get(f"{ADS}/{ad_id}/words").status_code == 404
    assert _send(user_b, ad_id, {"headline": "x"}).status_code == 404


def test_the_page_can_get_the_bytes_of_the_version_it_reads(user_a):
    ad_id = _ad(user_a)

    answer = user_a.client.get(f"{ADS}/{ad_id}/versions/1/image?direct=true", follow_redirects=False)

    assert (answer.status_code, answer.headers["content-type"]) == (200, "image/png")


def test_the_rule_comes_goes_and_comes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for move, revision, there in (
        (command.upgrade, "0066", True),
        (command.downgrade, "0065", False),
        (command.upgrade, "0066", True),
    ):
        move(config, revision)
        with engine.connect() as connection:
            codes = set(connection.scalars(select(CheckRule.code)))
        assert (RULE in codes) is there
