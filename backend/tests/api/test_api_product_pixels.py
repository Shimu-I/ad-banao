"""The finished picture in storage must show the seller's photo, or the ad cannot be approved (P6-08)."""

import io

import pytest
from PIL import Image, ImageDraw
from sqlalchemy import func, select

from alembic import command
from app.db.models import CheckRule
from app.db.session import make_engine, make_sessionmaker
from app.rendering.scene import RENDERER_VERSION
from tests.api.test_api_ad_versions import ADS, _ad, _approve, _edit
from tests.api.test_api_fact_rules import _checks
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)


def _stored(user, monkeypatch, change):
    """Let storage answer with a changed copy of every finished picture."""
    storage = user.client.app.state.resources.storage
    real = storage.get
    monkeypatch.setattr(storage, "get", lambda key: change(real(key)) if key.startswith("ads/") else real(key))


def _painted(png):
    with Image.open(io.BytesIO(png)) as stored:
        picture = stored.convert("RGB")
    wide, high = picture.size
    ImageDraw.Draw(picture).ellipse((wide * 0.15, high * 0.4, wide * 0.3, high * 0.6), fill="#2255cc")
    out = io.BytesIO()
    picture.save(out, "PNG")
    return out.getvalue()


def test_an_ad_as_it_was_drawn_passes(user_a):
    ad_id = _ad(user_a)

    result, checks = _checks(user_a.client, ad_id)

    assert result == "verified"
    assert (checks["product_pixels"]["code"], checks["product_pixels"]["blocking"]) == ("product_ok", True)
    _approve(user_a, ad_id)


def test_a_changed_product_in_the_picture_takes_the_approval_back(user_a, monkeypatch):
    ad_id = _ad(user_a)
    _approve(user_a, ad_id)
    _stored(user_a, monkeypatch, _painted)

    result, checks = _checks(user_a.client, ad_id)
    refused = user_a.client.post(f"{ADS}/{ad_id}/approve")

    assert (result, checks["product_pixels"]["code"]) == ("issue_found", "product_changed")
    assert checks["product_pixels"]["evidence"]["different"] > 0
    assert refused.json()["error"]["details"] == {"rules": ["product_pixels"]}
    assert user_a.client.get(f"{ADS}/{ad_id}").json()["status"] == "needs_fix"


def test_a_picture_that_is_gone_is_a_problem_until_the_ad_is_saved_again(user_a, monkeypatch):
    ad_id = _ad(user_a)
    with monkeypatch.context() as gone:
        _stored(user_a, gone, lambda _: None)
        assert _checks(user_a.client, ad_id)[1]["product_pixels"]["code"] == "picture_missing"

    _edit(user_a, ad_id, headline="Another line")

    assert _checks(user_a.client, ad_id)[1]["product_pixels"]["code"] == "product_ok"


def test_a_picture_of_an_older_renderer_is_not_called_changed(user_a, monkeypatch):
    ad_id = _ad(user_a)
    monkeypatch.setattr("app.services.ads.RENDERER_VERSION", RENDERER_VERSION + 1)
    assert _checks(user_a.client, ad_id)[1]["product_pixels"]["code"] == "product_ok"

    _stored(user_a, monkeypatch, _painted)
    result, checks = _checks(user_a.client, ad_id)

    assert (result, checks["product_pixels"]["code"]) == ("cannot_verify", "picture_old")


@pytest.mark.parametrize("rules", [["text_contrast"], None])
def test_a_repair_looks_at_the_new_picture(user_a, rules):
    ad_id = _ad(user_a)
    layout = {"button": {"color": "#8cc9a2", "fill": "#8cc9a2"}}
    _edit(user_a, ad_id, layout=layout)

    answer = user_a.client.post(f"{ADS}/{ad_id}/fix", json={"rules": rules} if rules else {}).json()

    found = {one["rule"]: one["code"] for one in answer["verification"]["checks"]}
    assert [one["rule"] for one in answer["fixed"]] == ["text_contrast"]
    assert found["product_pixels"] == "product_ok"


def test_the_rule_comes_goes_and_comes_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    steps = ((command.upgrade, "0066", 14), (command.upgrade, "0067", 15), (command.downgrade, "0066", 14))
    for move, revision, number in (*steps, (command.upgrade, "0067", 15)):
        move(config, revision)
        with make_sessionmaker(engine)() as session:
            assert session.scalar(select(func.count()).select_from(CheckRule)) == number
