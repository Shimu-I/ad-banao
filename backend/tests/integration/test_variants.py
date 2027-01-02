"""Three ads for a brief: made in one job, picked as version 1, and thrown away after a day (P5-15).

The proposed cases are in docs/agent/P1-25-proposed-cases.md (IT-VAR-001 to 008, IT-DB-021).
"""

import io
import json
import zipfile
from datetime import UTC, date, datetime, timedelta

import pytest
from PIL import Image
from sqlalchemy import func, inspect, select, text, update
from sqlalchemy.exc import IntegrityError

from alembic import command
from app.db.models import (
    Ad,
    AdEvent,
    AdVariant,
    AdVersion,
    AiUsage,
    AuditEvent,
    Brand,
    Brief,
    DesignSpecRecord,
    File,
    User,
)
from app.db.session import make_engine
from app.domain.events import AdEventKind
from app.domain.jobs import SystemJobKind
from app.factory import job_worker
from app.repositories import UnusedFileRepository
from app.services import variants as service_module
from app.services.uow import request_units
from app.services.variants import KEPT_FOR, VariantDiscard, VariantService
from tests.integration.test_account_data import app, person, restore, rows, with_content, zip_of  # noqa: F401
from tests.integration.test_migrations import _config, db_url  # noqa: F401  (db_url is a fixture)

REASONS = {"layout", "palette", "fonts", "background"}


class Shop:
    """A seller with a product and a brief, seen through the API."""

    def __init__(self, app, email="rina@example.com", **brief):  # noqa: F811
        self.client = person(app, email)
        with_content(self.client)
        self.product = self.client.get("/api/v1/products").json()["items"][0]
        wanted = {"product_id": self.product["id"], "goal": "offer", "segment": "family_shoppers", "language": "en"}
        made = self.client.post("/api/v1/briefs", json=wanted | brief)
        assert made.status_code == 201, made.text
        self.brief = made.json()["id"]

    def generate(self, **headers):
        return self.client.post(f"/api/v1/briefs/{self.brief}/variants", headers=headers)

    def made(self):
        answer = self.generate()
        assert answer.status_code == 201, answer.text
        return answer.json()

    def latest(self):
        answer = self.client.get(f"/api/v1/briefs/{self.brief}/variants")
        assert answer.status_code == 200, answer.text
        return answer.json()

    def pick(self, design, number=1):
        return self.client.post(f"/api/v1/designs/{design['id']}/variants/{number}/pick")


@pytest.fixture
def shop(app):  # noqa: F811
    return Shop(app)


def _age(rows, hours):  # noqa: F811
    """Make every design and variant that much older."""
    for model in (DesignSpecRecord, AdVariant):
        rows.execute(update(model).values(created_at=datetime.now(UTC) - timedelta(hours=hours)))
    rows.commit()


def _count(rows, model):  # noqa: F811
    found = rows.scalar(select(func.count()).select_from(model))
    rows.rollback()
    return found


# --- IT-VAR-001: one job makes three ads ----------------------------------------------------------------------------


def test_one_job_makes_three_different_ads_with_their_reasons(shop, rows):  # noqa: F811
    accepted = shop.generate(Prefer="respond-async")

    assert accepted.status_code == 202, accepted.text
    job = shop.client.get(accepted.headers["Location"]).json()
    assert (job["kind"], job["status"]) == ("ad.variants", "succeeded")
    design = shop.latest()
    assert job["result"] == {"ad_id": None, "content_hash": None, "design_id": design["id"]}
    assert [one["number"] for one in design["variants"]] == [1, 2, 3]
    assert all(design["strategy"].values())
    pictures = set()
    for one in design["variants"]:
        assert set(one["reasons"]) == REASONS
        assert all(one["reasons"][name] for name in REASONS - {"background"})
        assert all((one["headline"], one["cta"]))
        assert one["ad_id"] is None
        assert one["background_source"] in {"library", "generated", "procedural"}
        picture = shop.client.get(one["image_url"])
        assert Image.open(io.BytesIO(picture.content)).size == (1200, 630)
        pictures.add(picture.content)
    assert len(pictures) == 3
    assert len({row.scene["design"]["archetype"] for row in rows.scalars(select(AdVariant))}) == 3
    assert _count(rows, Ad) == 1  # the one of with_content: a suggestion is no ad


def test_the_request_itself_can_make_them_too(shop):
    assert shop.latest() is None
    assert shop.made() == shop.latest()


def test_a_reason_about_another_background_than_the_real_one_is_left_out(shop, rows):  # noqa: F811
    design = shop.made()

    plan = rows.scalars(select(DesignSpecRecord.spec)).one()
    for one, planned in zip(design["variants"], plan["variants"], strict=True):
        same = one["background_source"] == planned["background"]["source"]
        assert one["reasons"]["background"] == (planned["rationale"]["background"] if same else None)
    assert {row.background_source for row in rows.scalars(select(AdVariant))} == {
        one["background_source"] for one in design["variants"]
    }


def test_no_transaction_is_open_while_an_ad_is_drawn(shop, app, rows, monkeypatch):  # noqa: F811
    of_app, draw, seen = app.state.resources, service_module.draw_scene, []
    user_id = rows.scalar(select(User.id))
    rows.rollback()

    def watched(*args, **kwargs):
        seen.append(rows.in_transaction())
        return draw(*args, **kwargs)

    monkeypatch.setattr(service_module, "draw_scene", watched)
    service = VariantService(request_units(rows), of_app.storage, of_app.ai_router, of_app.settings)
    service.generate(user_id, shop.brief)

    assert seen == [False] * 3


# --- IT-VAR-002: a pick becomes version 1 ---------------------------------------------------------------------------


def test_a_pick_is_version_one_of_a_new_ad_with_its_design(shop, rows):  # noqa: F811
    design = shop.made()
    wanted = design["variants"][1]
    shown = shop.client.get(wanted["image_url"]).content

    picked = shop.pick(design, 2)

    assert picked.status_code == 201, picked.text
    ad = picked.json()
    assert (ad["status"], ad["approved"], ad["headline"]) == ("draft", False, wanted["headline"])
    assert ad["product_id"] == shop.product["id"]
    version = rows.scalars(select(AdVersion).where(AdVersion.ad_id == ad["id"])).one()
    assert (version.version_no, version.design_spec_id) == (1, design["id"])
    assert shop.client.get(ad["image_url"]).content == shown  # what they saw is what they get
    assert [one["ad_id"] for one in shop.latest()["variants"]] == [None, ad["id"], None]


def test_the_same_pick_twice_is_the_same_ad_and_another_one_is_another_ad(shop, rows):  # noqa: F811
    design = shop.made()

    first, again, other = shop.pick(design, 1), shop.pick(design, 1), shop.pick(design, 3)

    assert first.json()["id"] == again.json()["id"] != other.json()["id"]
    assert _count(rows, Ad) == 3


def test_later_versions_keep_the_design_and_a_picked_ad_can_be_approved(shop, rows):  # noqa: F811
    design = shop.made()
    ad = shop.pick(design).json()
    at = f"/api/v1/ads/{ad['id']}"

    checked = shop.client.post(f"{at}/verify").json()
    assert (checked["result"], [one["message"] for one in checked["checks"] if one["result"] != "verified"]) == (
        "verified",
        [],
    )
    assert shop.client.post(f"{at}/approve").json()["approved"] is True
    edited = shop.client.patch(at, json={"headline": "Another headline", "size": "ig"})
    assert (edited.status_code, edited.json()["approved"]) == (200, False)
    assert shop.client.post(f"{at}/versions/1/revert").status_code == 200

    links = rows.scalars(select(AdVersion.design_spec_id).where(AdVersion.ad_id == ad["id"])).all()
    assert links == [design["id"]] * 3


def test_unknown_foreign_and_old_suggestions_are_not_found(shop, app, rows):  # noqa: F811
    design, stranger = shop.made(), person(app, "karim@example.com")
    paths = [f"/api/v1/designs/{design['id']}/variants/1/image", f"/api/v1/briefs/{shop.brief}/variants"]

    assert [stranger.get(path).status_code for path in paths] == [404, 404]
    assert stranger.post(f"/api/v1/briefs/{shop.brief}/variants").status_code == 404
    assert stranger.post(f"/api/v1/designs/{design['id']}/variants/1/pick").status_code == 404
    assert shop.pick({"id": 999}).status_code == 404
    assert [shop.pick(design, number).status_code for number in (0, 4, 2**31)] == [422] * 3  # no smallint holds these
    _age(rows, 25)
    assert shop.latest() is None
    assert shop.client.get(paths[0]).status_code == 404
    assert shop.pick(design).status_code == 404
    assert _count(rows, Ad) == 1


# --- IT-VAR-003: what does not become a suggestion ------------------------------------------------------------------


def test_an_archived_brief_and_a_product_without_a_price_get_no_suggestions(shop, rows):  # noqa: F811
    at = f"/api/v1/briefs/{shop.brief}"
    shop.client.post(f"{at}/archive")
    assert shop.generate().status_code == 409
    failed = shop.client.get(shop.generate(Prefer="respond-async").headers["Location"]).json()
    assert (failed["status"], failed["error"]["status"]) == ("failed", 409)
    shop.client.post(f"{at}/restore")
    rows.execute(text("update products set price = null, compare_at_price = null"))
    rows.commit()
    assert shop.generate().status_code == 422
    assert _count(rows, AdVariant) == 0
    assert (rows.scalar(select(func.sum(AiUsage.units))) or 0) == 0  # a refusal costs nothing


def test_a_day_has_a_limit(shop, app):  # noqa: F811
    limit = app.state.settings.ai.variants_daily_limit
    assert limit >= 10

    for _ in range(3):
        shop.made()
    with app.state.resources.sessionmaker() as session:
        session.execute(update(AiUsage).where(AiUsage.kind == "ad_variants").values(units=limit))
        session.commit()
    refused = shop.generate()

    assert refused.status_code == 429
    assert "sets of suggested ads" in refused.json()["error"]["message"]


# --- IT-VAR-004: ad_events ------------------------------------------------------------------------------------------


def test_picks_and_regenerations_are_recorded(shop, rows):  # noqa: F811
    first = shop.made()
    assert rows.scalars(select(AdEvent).where(AdEvent.event == AdEventKind.REGENERATED)).all() == []
    rows.rollback()
    second = shop.made()
    ad = shop.pick(second, 3).json()
    shop.pick(second, 3)  # a double click

    again = rows.scalars(select(AdEvent).where(AdEvent.event == AdEventKind.REGENERATED)).one()
    assert (again.brief_id, again.ad_id, again.ad_version_id) == (shop.brief, None, None)
    assert again.facts == {"design_id": second["id"], "instead_of": first["id"]}
    pick = rows.scalars(select(AdEvent).where(AdEvent.event == AdEventKind.PICKED)).one()
    scene = rows.scalar(select(AdVersion.scene).where(AdVersion.ad_id == ad["id"]))
    assert (pick.ad_id, pick.brief_id, pick.created_by) == (ad["id"], shop.brief, again.created_by)
    assert pick.facts == {
        "variant": 3,
        "design_id": second["id"],
        "archetype": scene["design"]["archetype"],
        "copy_source": "basic",
        "background": second["variants"][2]["background_source"],
    }
    actions = rows.scalars(select(AuditEvent.action)).all()
    assert (actions.count("variants_generated"), actions.count("ad_created")) == (2, 2)  # one is with_content's


def test_an_event_is_about_an_ad_or_a_brief(shop, rows):  # noqa: F811
    shop.made()
    for columns, values in (("", ""), (", ad_id", ", (select min(id) from ads)")):
        with pytest.raises(IntegrityError):
            rows.execute(text(f"insert into ad_events (event{columns}) values ('picked'{values})"))  # noqa: S608
        rows.rollback()


# --- IT-VAR-005: thrown away after a day ----------------------------------------------------------------------------


def test_after_a_day_only_what_was_picked_is_left(shop, rows):  # noqa: F811
    unused, used = shop.made(), shop.made()
    ad = shop.pick(used, 2).json()
    discard = VariantDiscard(request_units(rows))
    _age(rows, 23)
    assert (discard.run().designs, _count(rows, AdVariant)) == (0, 6)
    _age(rows, 26)

    report = discard.run()

    assert (report.designs, report.variants) == (1, 6)
    assert rows.scalars(select(DesignSpecRecord.id)).all() == [used["id"]] != [unused["id"]]
    assert _count(rows, AdVariant) == 0
    kept = rows.get_one(Ad, ad["id"]).current_version.render
    assert kept.deleted_at is None
    marked = rows.scalar(select(func.count(File.id)).where(File.deleted_at.is_not(None), File.kind == "ad_render"))
    assert marked >= 2  # the clean-up of the files takes these after a week
    assert shop.client.get(ad["image_url"]).status_code == 200


def test_a_picture_that_a_suggestion_shows_is_no_leftover(shop, rows):  # noqa: F811
    shop.made()
    variant = rows.scalars(select(AdVariant)).first()
    files = [variant.picture, *([variant.background] if variant.background else [])]
    for file in files:
        UnusedFileRepository(rows).mark_if_unused(file, datetime.now(UTC))
    rows.commit()
    rows.expire_all()

    assert [file.deleted_at for file in files] == [None] * len(files)


def test_the_worker_discards_once_a_day(app):  # noqa: F811
    assert SystemJobKind.VARIANTS_DISCARD in job_worker(app.state.resources)._daily
    assert timedelta(hours=24) == KEPT_FOR


# --- IT-VAR-006: the checks know the offer of the brief -------------------------------------------------------------


def test_the_offer_of_the_brief_supports_the_words_of_its_ad(app, rows):  # noqa: F811
    offer = {"offer_text": "7 cups free", "offer_ends_on": (date.today() + timedelta(days=9)).isoformat()}  # noqa: DTZ011
    shop = Shop(app, **offer)
    ad = shop.pick(shop.made()).json()
    at = f"/api/v1/ads/{ad['id']}"
    shop.client.patch(at, json={"tagline": "7 cups free with every bottle"})

    def claims():
        return [one for one in shop.client.post(f"{at}/verify").json()["checks"] if one["module"] == "claims"]

    assert [one["result"] for one in claims()] == ["verified"]
    assert shop.client.patch(f"/api/v1/briefs/{shop.brief}", json={"offer_text": "One cup"}).status_code == 200
    assert [one["evidence"]["found"] for one in claims()] == ["7"]  # the offer is another one now


def test_a_changed_contact_is_found(app, rows):  # noqa: F811
    shop = Shop(app)
    brand = f"/api/v1/brands/{shop.product['brand_id']}"
    assert shop.client.patch(brand, json={"whatsapp": "01711223344", "delivery_area": "Dhaka"}).status_code == 200
    ad = shop.pick(shop.made()).json()
    at = f"/api/v1/ads/{ad['id']}"

    assert "1711223344" in ad["contact"].replace(" ", "").replace("-", "")
    assert ad["post"]["info"] == {"delivery": "Dhaka", "order": ad["contact"]}
    assert shop.client.post(f"{at}/verify").json()["result"] == "verified"
    shop.client.patch(brand, json={"whatsapp": "01811223344"})
    found = shop.client.post(f"{at}/verify").json()
    assert found["result"] == "issue_found"
    assert "brand" in {one["module"] for one in found["checks"] if one["result"] == "issue_found"}


# --- IT-VAR-007: what the editor gets -------------------------------------------------------------------------------


def test_an_ad_says_how_it_was_designed(shop):
    ad = shop.pick(shop.made()).json()
    spec = shop.client.get("/api/v1/render/spec").json()

    design = ad["design"]
    [arrangement] = [
        one
        for one in spec["arrangements"]
        if (one["key"], one["playbook_version"]) == (design["archetype"], design["playbook_version"])
    ]
    assert set(design["slots"]) <= set(arrangement["layouts"]["fb"])
    assert set(design["colors"]) == {"background", "surface", "text", "accent", "on_accent"}
    old = shop.client.get("/api/v1/ads").json()["items"][-1]
    assert (old["design"], old["badge"], old["contact"]) == (None, None, None)


def test_the_badge_and_the_contact_can_be_moved_but_not_written(shop):
    ad = shop.pick(shop.made()).json()
    at = f"/api/v1/ads/{ad['id']}"
    assert ad["badge"]

    moved = shop.client.patch(at, json={"layout": {"badge": {"x": 5, "y": 6, "fill": "#112233"}, "contact": {"x": 9}}})
    assert moved.status_code == 200, moved.text
    assert moved.json()["layout"]["badge"] == {"x": 5.0, "y": 6.0, "fill": "#112233"}
    assert shop.client.patch(at, json={"badge": "90% off"}).status_code == 422


# --- IT-VAR-008: backup ---------------------------------------------------------------------------------------------


def test_a_backup_keeps_the_link_from_an_ad_to_its_design(shop, app, rows):  # noqa: F811
    design = shop.made()
    shop.pick(design)
    backup = shop.client.get("/api/v1/users/me/export").content
    other = person(app, "karim@example.com")

    assert restore(other, backup).status_code == 200

    theirs = rows.scalars(select(AdVersion).where(AdVersion.design_spec_id.not_in([design["id"]]))).one()
    assert rows.get_one(DesignSpecRecord, theirs.design_spec_id).workspace_id == theirs.workspace_id
    rows.rollback()
    document = json.loads(zipfile.ZipFile(io.BytesIO(backup)).read("adbanao-backup.json"))
    for one in document["ads"]:
        one["design_id"], one["scene"]["design"] = ["x"], "damaged"
    assert restore(other, zip_of(document)).status_code == 200
    assert {one["design"] is None for one in other.get("/api/v1/ads").json()["items"]} == {True, False}


# --- IT-DB-021: the table and its migration -------------------------------------------------------------------------


def test_the_database_keeps_suggestions_in_their_workspace(shop, app, rows):  # noqa: F811
    shop.made()
    other = Shop(app, "karim@example.com")
    theirs = other.made()["id"]
    mine = rows.scalar(select(func.min(AdVariant.id)))
    for change in (f"design_spec_id = {theirs}", "number = 4", "background_source = 'magic'", "number = 2"):
        with pytest.raises(IntegrityError):
            rows.execute(text(f"update ad_variants set {change} where id = {mine}"))  # noqa: S608
        rows.rollback()

    assert shop.client.post("/api/v1/users/me/delete", json={"password": "blue-River-42"}).status_code == 204
    assert _count(rows, AdVariant) == 3
    assert (_count(rows, Brief), _count(rows, Brand)) == (1, 1)


def test_the_migration_goes_up_down_and_up(db_url):  # noqa: F811
    config, engine = _config(db_url), make_engine(db_url)
    for go, revision, there in (
        (command.upgrade, "0060", True),
        (command.downgrade, "0059", False),
        (command.upgrade, "0060", True),
    ):
        go(config, revision)
        found = inspect(engine)
        events = {column["name"]: column["nullable"] for column in found.get_columns("ad_events")}
        assert found.has_table("ad_variants") is there
        assert (events.get("brief_id", False), events["ad_id"], events["ad_version_id"]) == (there, there, there)
    engine.dispose()
