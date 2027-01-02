"""The fact rules through the API: an offer that ends, a discount that is wrong, a logo that changes (P6-03)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from alembic import command
from app.db.models import Brief, CheckRule, VerificationFinding
from app.db.session import make_engine, make_sessionmaker
from tests.api.test_api_ad_versions import ADS, _ad, _approve, _edit
from tests.api.test_api_brand_profile import _logo
from tests.integration.test_account_data import app, rows  # noqa: F401  (fixtures)
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)
from tests.integration.test_variants import Shop


def _checks(client, ad_id):
    answer = client.post(f"{ADS}/{ad_id}/verify").json()
    return answer["result"], {one["rule"]: one for one in answer["checks"]}


def test_an_ad_cannot_be_approved_after_its_offer_ended(app, rows):  # noqa: F811
    last = date.today() + timedelta(days=9)  # noqa: DTZ011
    shop = Shop(app, offer_text="7 cups free", offer_ends_on=last.isoformat())
    ad_id = shop.pick(shop.made()).json()["id"]
    assert _checks(shop.client, ad_id)[1]["offer_running"]["result"] == "verified"
    [brief] = rows.scalars(select(Brief)).all()
    brief.offer_ends_on = last - timedelta(days=30)
    rows.commit()

    result, checks = _checks(shop.client, ad_id)
    refused = shop.client.post(f"{ADS}/{ad_id}/approve")

    assert (result, checks["offer_running"]["code"]) == ("issue_found", "offer_over")
    assert refused.json()["error"]["details"] == {"rules": ["offer_running"]}


def test_a_wrong_discount_stops_the_approval(user_a):
    ad_id = _ad(user_a)
    product = user_a.client.get(f"{ADS}/{ad_id}").json()["product_id"]
    price = {"price": "1000", "original_price": "1500", "key_features": ["50% off"]}
    assert user_a.client.patch(f"/api/v1/products/{product}", json=price).status_code == 200
    new = user_a.client.post(f"/api/v1/products/{product}/ads", json={"headline": "Now 50% off"}).json()["id"]

    result, checks = _checks(user_a.client, new)

    assert (result, checks["offer_maths"]["result"]) == ("issue_found", "issue_found")
    assert checks["offer_maths"]["values"]["real"] == "33.33"


def test_a_new_logo_is_advice_until_the_ad_is_saved_again(user_a):
    ad_id = _ad(user_a)
    logo = f"/api/v1/brands/{user_a.brand['id']}/logo"
    assert user_a.client.post(logo, files=_logo()).status_code == 200

    result, checks = _checks(user_a.client, ad_id)
    assert (result, checks["logo_matches"]["code"]) == ("verified", "logo_missing")

    _edit(user_a, ad_id, headline="Another line")
    assert _checks(user_a.client, ad_id)[1]["logo_matches"]["code"] == "logo_ok"
    _approve(user_a, ad_id)


@pytest.mark.parametrize(("stored", "code"), [(None, "logo_lost"), (b"other bytes", "logo_damaged")])
def test_a_logo_that_is_gone_or_changed_in_storage_is_noticed(user_a, monkeypatch, stored, code):
    assert user_a.client.post(f"/api/v1/brands/{user_a.brand['id']}/logo", files=_logo()).status_code == 200
    ad_id = _ad(user_a)
    key = user_a.client.get(f"/api/v1/brands/{user_a.brand['id']}").json()["logo_path"]
    storage = user_a.client.app.state.resources.storage
    real = storage.get
    monkeypatch.setattr(storage, "get", lambda wanted: stored if wanted == key else real(wanted))

    assert _checks(user_a.client, ad_id)[1]["logo_matches"]["code"] == code


def test_the_rules_come_go_and_come_back(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    steps = ((command.upgrade, "0063", 10), (command.upgrade, "0064", 13), (command.downgrade, "0063", 10))
    for move, revision, number in (*steps, (command.upgrade, "0064", 13)):
        move(config, revision)
        with make_sessionmaker(engine)() as session:
            assert session.scalar(select(func.count()).select_from(CheckRule)) == number
            assert session.scalar(select(func.count()).select_from(VerificationFinding)) == 0
