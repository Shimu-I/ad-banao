"""POST /ads/{id}/fix: a repaired version, its check, and what was fixed (P6-04)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from alembic import command
from app.db.models import AdVersion, Brief, Product, VerificationFinding, VerificationRun
from app.db.session import make_engine
from tests.api.conftest import photo_bytes
from tests.api.test_api_ad_versions import ADS, _ad, _approve, _edit, _history
from tests.integration.test_account_data import app, rows  # noqa: F401  (fixtures)
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)
from tests.integration.test_variants import Shop


def _fix(user, ad_id, **body):
    answer = user.client.post(f"{ADS}/{ad_id}/fix", json=body)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _price(user, price):
    assert user.client.patch(f"/api/v1/products/{user.product['id']}", json={"price": price}).status_code == 200


def test_a_repair_is_a_new_version_that_still_needs_approval(user_a, db_session):
    ad_id = _ad(user_a)
    _approve(user_a, ad_id)
    _price(user_a, "999")
    _edit(user_a, ad_id, headline="The best oil, guaranteed")

    done = _fix(user_a, ad_id)

    assert (done["verification"]["result"], done["verification"]["current"]) == ("verified", True)
    assert {one["rule"] for one in done["fixed"]} == {"price_matches", "claims_supported"}
    assert {one["fixed_by"] for one in done["fixed"]} == {"rules"}  # no AI is set up here
    assert (done["ad"]["approved"], done["ad"]["status"]) == (False, "verified")
    assert "best" not in done["ad"]["headline"].lower()
    assert [one["version_no"] for one in _history(user_a, ad_id)["items"]] == [3, 2, 1]
    assert user_a.client.get(f"{ADS}/{ad_id}/verification").json() == done["verification"]
    # The run of the broken version says what was repaired.
    runs = db_session.scalars(select(VerificationRun).order_by(VerificationRun.id)).all()
    repaired = {one.rule_code for one in runs[-2].findings if one.fixed_by}
    assert (repaired, runs[-2].outcome.value) == ({"price_matches", "claims_supported"}, "issue_found")
    assert not any(one.fixed_by for one in runs[-1].findings)
    _approve(user_a, ad_id)


def test_a_second_fix_makes_no_version(user_a, db_session):
    ad_id = _ad(user_a)
    _price(user_a, "999")
    _fix(user_a, ad_id)
    versions = db_session.scalar(select(func.count()).select_from(AdVersion))

    done = _fix(user_a, ad_id)

    assert (done["fixed"], done["verification"]["result"]) == ([], "verified")
    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(AdVersion)) == versions


def test_without_a_body_everything_is_repaired(user_a):
    ad_id = _ad(user_a)
    _price(user_a, "999")

    answer = user_a.client.post(f"{ADS}/{ad_id}/fix")

    # The basic description names the old price, so its words are written again too.
    assert {one["rule"] for one in answer.json()["fixed"]} == {"price_matches", "claims_supported"}
    assert answer.json()["verification"]["result"] == "verified"


def test_an_approval_stays_when_there_was_nothing_to_fix(user_a):
    ad_id = _ad(user_a)
    _approve(user_a, ad_id)

    assert _fix(user_a, ad_id)["ad"]["approved"] is True


def test_only_the_named_rule_is_fixed(user_a):
    ad_id = _ad(user_a, headline="The best oil, guaranteed")
    _price(user_a, "999")

    done = _fix(user_a, ad_id, rules=["price_matches"])

    assert [one["rule"] for one in done["fixed"]] == ["price_matches"]
    assert done["ad"]["headline"] == "The best oil, guaranteed"
    assert done["verification"]["result"] == "issue_found"


@pytest.mark.parametrize("body", [{"rules": ["no_such_rule"]}, {"rules": []}, {"more": 1}])
def test_a_wrong_wish_is_refused(user_a, body):
    assert user_a.client.post(f"{ADS}/{_ad(user_a)}/fix", json=body).status_code == 422


def test_an_ad_of_another_workspace_does_not_exist(user_a, user_b):
    assert user_b.client.post(f"{ADS}/{_ad(user_a)}/fix", json={}).status_code == 404


def test_a_change_during_the_repair_is_not_overwritten(user_a, monkeypatch):
    ad_id = _ad(user_a)
    _price(user_a, "999")
    from app.services import ads as service

    real = service.draw_scene

    def slow(scene, storage, turn):
        monkeypatch.setattr(service, "draw_scene", real)
        _edit(user_a, ad_id, headline="My newer words")
        return real(scene, storage, turn)

    monkeypatch.setattr(service, "draw_scene", slow)

    assert user_a.client.post(f"{ADS}/{ad_id}/fix", json={}).status_code == 409
    assert user_a.client.get(f"{ADS}/{ad_id}").json()["headline"] == "My newer words"


def test_the_column_comes_goes_and_comes_back(db_url):  # noqa: F811
    from sqlalchemy import inspect

    config, engine = _config(db_url), make_engine(db_url)
    for move, revision, there in (
        (command.upgrade, "0065", True),
        (command.downgrade, "0064", False),
        (command.upgrade, "0065", True),
    ):
        move(config, revision)
        columns = {one["name"] for one in inspect(engine).get_columns(VerificationFinding.__tablename__)}
        assert ("fixed_by" in columns) is there


def test_each_result_says_whether_it_stops_the_approval_and_can_be_repaired(user_a):
    ad_id = _ad(user_a)
    clean = user_a.client.post(f"{ADS}/{ad_id}/verify").json()["checks"]
    _price(user_a, "999")
    _edit(user_a, ad_id, layout={"headline": {"fs": 1.2}})

    checks = {one["rule"]: one for one in user_a.client.post(f"{ADS}/{ad_id}/verify").json()["checks"]}

    assert not any(one["fixable"] for one in clean)  # nothing to repair
    found = {rule: (one["result"], one["blocking"], one["fixable"]) for rule, one in checks.items()}
    assert found["price_matches"] == ("issue_found", True, True)
    assert found["text_size"] == ("issue_found", False, True)
    assert found["photo_unchanged"] == ("verified", True, False)


def _new_photo(user):
    picture = ("new.jpg", photo_bytes(color=(9, 90, 9)), "image/jpeg")
    sent = user.client.post(f"/api/v1/products/{user.product['id']}/image", files={"file": picture})
    assert sent.status_code == 200, sent.text


def _scene(db_session):
    db_session.expire_all()
    return db_session.scalars(select(AdVersion).order_by(AdVersion.id.desc())).first().scene


def test_a_new_photo_of_the_product_can_be_put_into_the_ad(user_a, db_session):
    ad_id = _ad(user_a)
    _approve(user_a, ad_id)
    before = _scene(db_session)
    _new_photo(user_a)
    checks = {one["rule"]: one for one in user_a.client.post(f"{ADS}/{ad_id}/verify").json()["checks"]}
    assert (checks["photo_unchanged"]["result"], checks["photo_unchanged"]["fixable"]) == ("issue_found", True)

    done = _fix(user_a, ad_id, rules=["photo_unchanged"])

    now = _scene(db_session)
    product = db_session.get(Product, user_a.product["id"])
    assert [one["rule"] for one in done["fixed"]] == ["photo_unchanged"]
    assert (done["verification"]["result"], done["ad"]["approved"]) == ("verified", False)
    assert now == {**before, "photo_key": product.image_path}
    assert now["photo_key"] != before["photo_key"]
    storage = user_a.client.app.state.resources.storage
    assert storage.get(now["photo_key"]) == photo_bytes(color=(9, 90, 9))  # the seller's own file, byte for byte


@pytest.mark.parametrize("damaged", [b"no picture", None])
def test_a_damaged_picture_is_drawn_again(user_a, db_session, damaged):
    ad_id = _ad(user_a)
    before, good = _scene(db_session), user_a.client.get(f"{ADS}/{ad_id}/image").content
    storage = user_a.client.app.state.resources.storage
    key = db_session.scalars(select(AdVersion).order_by(AdVersion.id.desc())).first().render.storage_key
    if damaged is None:
        storage.delete(key)
    else:
        storage.put(key, damaged, "image/png")

    done = _fix(user_a, ad_id, rules=["product_pixels"])

    assert [one["rule"] for one in done["fixed"]] == ["product_pixels"]
    assert (done["verification"]["result"], done["ad"]["approved"]) == ("verified", False)
    assert [one["version_no"] for one in _history(user_a, ad_id)["items"]] == [2, 1]
    assert _scene(db_session) == before
    assert user_a.client.get(f"{ADS}/{ad_id}/image").content == good
    assert _fix(user_a, ad_id)["fixed"] == []
    _approve(user_a, ad_id)


def test_a_problem_nobody_can_repair_says_so(app, rows):  # noqa: F811
    last = date.today() + timedelta(days=9)  # noqa: DTZ011
    shop = Shop(app, offer_text="7 cups free", offer_ends_on=last.isoformat())
    ad_id = shop.pick(shop.made()).json()["id"]
    [brief] = rows.scalars(select(Brief)).all()
    brief.offer_ends_on = last - timedelta(days=30)
    rows.commit()

    checks = {one["rule"]: one for one in shop.client.post(f"{ADS}/{ad_id}/verify").json()["checks"]}

    assert (checks["offer_running"]["result"], checks["offer_running"]["fixable"]) == ("issue_found", False)
