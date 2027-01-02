"""Ads: a draft is made from a product, saved to the user's account, drawn again after an edit, private to its owner."""

import io

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("pydantic_settings")
pytest.importorskip("httpx")
try:
    import python_multipart  # noqa: F401
except ImportError:
    pytest.importorskip("multipart")

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from app.db.session import Base, make_sessionmaker
from tests.support.plugin import make_app, shared_engine, use_ai_providers

app = make_app()
engine = shared_engine()
SessionLocal = make_sessionmaker(engine)


def _sign_up(name):
    c = TestClient(app)
    r = c.post(
        "/api/v1/auth/signup",
        json={"email": f"{name}@example.com", "password": "blue-River-42", "display_name": name},
    )
    assert r.status_code == 201, r.text
    return c


@pytest.fixture
def people(monkeypatch):
    use_ai_providers(app, monkeypatch, [])  # basic text, no AI calls
    Base.metadata.create_all(bind=engine)
    with TestClient(app):
        rina, karim = _sign_up("rina"), _sign_up("karim")
        yield rina, karim
        rina.close()
        karim.close()
    Base.metadata.drop_all(bind=engine)


def _png(color=(10, 120, 60)):
    buf = io.BytesIO()
    Image.new("RGB", (900, 900), color).save(buf, "PNG")
    return buf.getvalue()


def _product(client, photo=True):
    brand = client.post("/api/v1/brands", json={"name": "Shonar Gram"}).json()
    product = client.post(
        "/api/v1/products",
        json={
            "brand_id": brand["id"],
            "name": "Mustard Oil",
            "price": "285",
            "unit": "500 g",
            "key_features": ["Cold pressed", "No added colour"],
        },
    ).json()
    if photo:
        r = client.post(f"/api/v1/products/{product['id']}/image", files={"file": ("p.png", _png(), "image/png")})
        assert r.status_code == 200, r.text
    return product


def _size(client, ad):
    r = client.get(ad["image_url"])
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.content[:8] == b"\x89PNG\r\n\x1a\n"
    return Image.open(io.BytesIO(r.content)).size, r.content


@pytest.mark.tc("API-AD-001")
def test_an_ad_is_saved_as_a_draft_with_text_and_a_picture(people):
    rina, _ = people
    product = _product(rina)
    r = rina.post(f"/api/v1/products/{product['id']}/ads", json={})
    assert r.status_code == 201, r.text
    ad = r.json()
    assert ad["status"] == "draft"
    assert ad["approved"] is False
    assert ad["copy_source"] == "basic"
    assert ad["headline"]
    assert ad["tagline"]
    assert ad["cta"]
    assert ad["description"]
    assert ad["size"] == "fb"
    assert ad["background"] is None
    assert _size(rina, ad)[0] == (1200, 630)
    # it shows up in the owner's list and can be fetched again (this is what the dashboard reads)
    assert [a["id"] for a in rina.get("/api/v1/ads").json()["items"]] == [ad["id"]]
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["headline"] == ad["headline"]
    assert [a["id"] for a in rina.get(f"/api/v1/ads?product_id={product['id']}").json()["items"]] == [ad["id"]]


@pytest.mark.tc("API-AD-001")
def test_the_user_can_choose_the_size_colours_background_and_words(people):
    rina, _ = people
    product = _product(rina)
    r = rina.post(
        f"/api/v1/products/{product['id']}/ads",
        json={
            "size": "story",
            "template": "sunrise",
            "background": "teal-wash",
            "headline": "My own headline",
            "tagline": "My tagline",
            "cta": "Buy",
            "description": "My description",
        },
    )
    assert r.status_code == 201, r.text
    ad = r.json()
    assert (ad["size"], ad["template"], ad["background"]) == ("story", "sunrise", "teal-wash")
    assert (ad["headline"], ad["tagline"], ad["cta"], ad["description"]) == (
        "My own headline",
        "My tagline",
        "Buy",
        "My description",
    )
    assert ad["copy_source"] == "you"
    assert _size(rina, ad)[0] == (1080, 1920)


@pytest.mark.parametrize(
    "body",
    [{"size": "huge"}, {"template": "neon"}, {"background": "../../etc/passwd"}, {"language": "fr"}, {"price": "1"}],
)
@pytest.mark.tc("API-AD-003")
def test_bad_choices_are_refused(people, body):
    rina, _ = people
    product = _product(rina)
    assert rina.post(f"/api/v1/products/{product['id']}/ads", json=body).status_code == 422
    assert rina.get("/api/v1/ads").json()["items"] == []


@pytest.mark.tc("API-AD-002")
def test_a_product_without_a_photo_cannot_make_an_ad(people):
    rina, _ = people
    product = _product(rina, photo=False)
    r = rina.post(f"/api/v1/products/{product['id']}/ads", json={})
    assert r.status_code == 422
    assert "issues" in r.json()["error"]["details"] or "issues" in str(r.json())


@pytest.mark.tc("API-AD-010")
def test_editing_draws_the_ad_again_and_changes_the_hash(people):
    rina, _ = people
    product = _product(rina)
    ad = rina.post(f"/api/v1/products/{product['id']}/ads", json={}).json()
    before = _size(rina, ad)[1]
    r = rina.patch(
        f"/api/v1/ads/{ad['id']}", json={"headline": "A new headline", "background": "autumn-leaves", "size": "ig"}
    )
    assert r.status_code == 200, r.text
    edited = r.json()
    assert edited["headline"] == "A new headline"
    assert edited["background"] == "autumn-leaves"
    assert edited["size"] == "ig"
    assert edited["copy_source"] == "you"
    size, after = _size(rina, edited)
    assert size == (1080, 1080)
    assert after != before
    # going back to the plain colour
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"background": None}).json()["background"] is None
    # an empty change changes nothing
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={}).status_code == 200
    for bad in ({"headline": None}, {"size": "huge"}, {"background": "nope"}):
        assert rina.patch(f"/api/v1/ads/{ad['id']}", json=bad).status_code == 422


@pytest.mark.tc("API-AD-006")
def test_the_users_own_layout_is_saved_and_drawn(people):
    rina, _ = people
    product = _product(rina)
    ad = rina.post(f"/api/v1/products/{product['id']}/ads", json={}).json()
    before = _size(rina, ad)[1]
    layout = {
        "headline": {"x": 12, "y": 30, "fs": 5},
        "price": {"hidden": True},
        "extras": [{"id": "a", "text": "Free delivery"}],
    }
    r = rina.patch(f"/api/v1/ads/{ad['id']}", json={"layout": layout})
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["layout"]["price"] == {"hidden": True}
    assert saved["layout"]["extras"][0]["text"] == "Free delivery"
    assert _size(rina, saved)[1] != before
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["layout"] == saved["layout"]
    # another size starts from its own default placement
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"size": "ig"}).json()["layout"] is None
    # a null layout goes back to the default
    rina.patch(f"/api/v1/ads/{ad['id']}", json={"layout": layout})
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"layout": None}).json()["layout"] is None
    for bad in (
        {"headline": {"x": 500}},
        {"headline": {"color": "red"}},
        {"nonsense": 1},
        {"extras": [{"id": "a", "text": ""}]},
    ):
        assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"layout": bad}).status_code == 422


@pytest.mark.tc("REG-045")
def test_a_hidden_added_text_is_saved_and_not_drawn(people):
    rina, _ = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()
    path = f"/api/v1/ads/{ad['id']}"
    added = {"id": "a", "text": "Free delivery", "x": 20.0, "y": 70.0, "w": 30.0, "fs": 3.0}

    def picture_with(*extras):
        saved = rina.patch(path, json={"layout": {"extras": extras}})
        assert saved.status_code == 200, saved.text
        return rina.get(f"{path}/image").content

    alone, shown = picture_with(), picture_with(added)
    assert picture_with({**added, "hidden": True}) == alone
    assert rina.get(path).json()["layout"]["extras"] == [{**added, "hidden": True}]
    assert picture_with(added) == shown
    many = [{**added, "id": str(n), "hidden": True} for n in range(7)]
    assert rina.patch(path, json={"layout": {"extras": many}}).status_code == 422


@pytest.mark.tc("REG-046")
@pytest.mark.parametrize("hidden", [False, True])
def test_a_rude_added_text_is_refused_like_a_rude_headline(people, hidden):
    rina, _ = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()
    layout = {"extras": [{"id": "a", "text": "Fine"}, {"id": "b", "text": "Damn good", "hidden": hidden}]}
    if not hidden:
        layout["extras"][1].pop("hidden")

    saved = rina.patch(f"/api/v1/ads/{ad['id']}", json={"layout": layout})
    preview = rina.post("/api/v1/render/preview", json={"ad_id": ad["id"], "layout": layout})

    assert [(one.status_code, one.json()["error"]["code"]) for one in (saved, preview)] == [
        (422, "inappropriate_text")
    ] * 2
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["layout"] is None


@pytest.mark.tc("API-AD-011")
def test_the_post_text_is_saved_with_the_ad(people):
    rina, _ = people
    product = _product(rina)
    ad = rina.post(f"/api/v1/products/{product['id']}/ads", json={}).json()
    post = {"texts": {"facebook": "Hello shoppers"}, "info": {"variations": "Red, Blue"}}
    r = rina.patch(f"/api/v1/ads/{ad['id']}", json={"post": post})
    assert r.status_code == 200, r.text
    assert r.json()["post"] == post
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["post"] == post
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"post": {"texts": {"x": "y" * 3001}}}).status_code == 422


@pytest.mark.tc("API-AD-004")
def test_an_edit_cancels_an_approval(people):
    rina, _ = people
    from app.db.models import Ad, AdApproval, AdStatus

    product = _product(rina)
    ad = rina.post(f"/api/v1/products/{product['id']}/ads", json={}).json()
    with SessionLocal() as db:  # approval is built in a later step; here it is set directly
        row = db.get(Ad, ad["id"])
        row.status, row.current_version.approval = AdStatus.APPROVED, AdApproval()
        db.commit()
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["approved"] is True
    edited = rina.patch(f"/api/v1/ads/{ad['id']}", json={"tagline": "Changed after approval"}).json()
    assert edited["approved"] is False
    assert edited["status"] == "draft"


@pytest.mark.tc("SEC-AUTHZ-001")
def test_nobody_else_can_see_or_change_the_ad(people):
    rina, karim = people
    product = _product(rina)
    ad = rina.post(f"/api/v1/products/{product['id']}/ads", json={}).json()
    assert karim.get("/api/v1/ads").json()["items"] == []
    assert karim.get(f"/api/v1/ads/{ad['id']}").status_code == 404
    assert karim.get(ad["image_url"]).status_code == 404
    assert karim.patch(f"/api/v1/ads/{ad['id']}", json={"headline": "x"}).status_code == 404
    assert karim.post(f"/api/v1/products/{product['id']}/ads", json={}).status_code == 404
    assert rina.get(f"/api/v1/ads/{ad['id']}").status_code == 200


@pytest.mark.tc("API-AUTH-014")
def test_signed_out_visitors_are_turned_away(people):
    anonymous = TestClient(app)
    for method, path in (("get", "/api/v1/ads"), ("get", "/api/v1/ads/1"), ("get", "/api/v1/ads/1/image")):
        assert getattr(anonymous, method)(path).status_code == 401
    assert anonymous.post("/api/v1/products/1/ads", json={}).status_code == 401
    assert anonymous.patch("/api/v1/ads/1", json={}).status_code == 401


@pytest.mark.tc("SEC-AUTHZ-001")
def test_the_original_photo_can_be_fetched_by_its_owner_only(people):
    rina, karim = people
    product = _product(rina, photo=False)
    assert rina.get(f"/api/v1/products/{product['id']}/photo").status_code == 404  # no photo yet
    data = _png((200, 30, 30))
    assert (
        rina.post(f"/api/v1/products/{product['id']}/image", files={"file": ("p.png", data, "image/png")}).status_code
        == 200
    )
    r = rina.get(f"/api/v1/products/{product['id']}/photo")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.content == data
    assert karim.get(f"/api/v1/products/{product['id']}/photo").status_code == 404
    assert TestClient(app).get(f"/api/v1/products/{product['id']}/photo").status_code == 401


class _FakeAI:
    name = "fake-ai"

    def complete(self, prompt):
        return (
            '{"description": "Cold pressed mustard oil from Shonar Gram, 500 g.", "headline": "Fresh Mustard Oil",'
            ' "tagline": "Cold pressed and pure", "cta": "Order now"}'
        )


@pytest.mark.tc("API-AD-008")
def test_rewrite_says_so_when_no_ai_is_available_and_changes_nothing(people):
    rina, _ = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()
    r = rina.post(f"/api/v1/ads/{ad['id']}/rewrite", json={"field": "headline"})
    assert r.status_code == 409
    assert "unchanged" in r.json()["error"]["message"]
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["headline"] == ad["headline"]


@pytest.mark.tc("API-AD-007", "API-AD-004")
def test_rewrite_replaces_one_text_labels_it_and_cancels_approval(people, monkeypatch):
    rina, karim = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()
    use_ai_providers(app, monkeypatch, [_FakeAI()])
    r = rina.post(f"/api/v1/ads/{ad['id']}/rewrite", json={"field": "headline"})
    assert r.status_code == 200, r.text
    new = r.json()
    assert new["headline"] == "Fresh Mustard Oil"
    assert new["tagline"] == ad["tagline"]
    assert new["cta"] == ad["cta"]
    assert new["copy_source"] == "mixed"
    assert new["status"] == "draft"
    assert new["approved"] is False
    assert karim.post(f"/api/v1/ads/{ad['id']}/rewrite", json={"field": "cta"}).status_code == 404
    assert rina.post(f"/api/v1/ads/{ad['id']}/rewrite", json={"field": "price"}).status_code == 422


@pytest.mark.tc("API-AD-010")
def test_resending_the_same_words_does_not_make_them_edited_by_you(people):
    rina, _ = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()
    same = rina.patch(f"/api/v1/ads/{ad['id']}", json={"headline": ad["headline"], "template": "sunrise"}).json()
    assert same["copy_source"] == "basic"
    changed = rina.patch(f"/api/v1/ads/{ad['id']}", json={"headline": "My own line"}).json()
    assert changed["copy_source"] == "you"


@pytest.mark.tc("API-VER-001", "API-VER-003")
def test_a_clean_ad_is_verified_and_an_edit_makes_the_report_old(people):
    rina, karim = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()
    assert rina.get(f"/api/v1/ads/{ad['id']}/verification").status_code == 404  # not checked yet
    r = rina.post(f"/api/v1/ads/{ad['id']}/verify")
    assert r.status_code == 200, r.text
    report = r.json()
    assert report["result"] == "verified"
    assert report["current"] is True
    assert {c["module"] for c in report["checks"]} == {"price", "claims", "brand", "integrity", "quality"}
    assert report["not_checked"]  # we say what is not checked
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["status"] == "verified"
    # editing the words means the old check no longer covers this ad
    rina.patch(f"/api/v1/ads/{ad['id']}", json={"headline": "My own line"})
    assert rina.get(f"/api/v1/ads/{ad['id']}/verification").json()["current"] is False
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["status"] == "draft"
    assert karim.post(f"/api/v1/ads/{ad['id']}/verify").status_code == 404


@pytest.mark.tc("API-VER-004")
def test_an_ad_with_an_unsupported_claim_needs_a_fix(people):
    rina, _ = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={"headline": "The best oil, guaranteed"}).json()
    report = rina.post(f"/api/v1/ads/{ad['id']}/verify").json()
    assert report["result"] == "issue_found"
    assert any(c["module"] == "claims" and c["result"] == "issue_found" for c in report["checks"])
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["status"] == "needs_fix"


@pytest.mark.tc("API-VER-002")
def test_a_price_changed_after_the_ad_was_made_is_caught(people):
    rina, _ = people
    product = _product(rina)
    ad = rina.post(f"/api/v1/products/{product['id']}/ads", json={}).json()
    assert rina.patch(f"/api/v1/products/{product['id']}", json={"price": "300"}).status_code == 200
    report = rina.post(f"/api/v1/ads/{ad['id']}/verify").json()
    price = next(c for c in report["checks"] if c["module"] == "price")
    assert price["result"] == "issue_found"
    assert report["result"] == "issue_found"


def _fake_painting():
    buf = io.BytesIO()
    Image.new("RGB", (1024, 1024), (200, 30, 120)).save(buf, "JPEG")
    return buf.getvalue()


@pytest.mark.tc("API-AD-012")
def test_an_ai_background_is_painted_used_and_private(people, monkeypatch):
    from app.providers import backgrounds

    rina, karim = people
    monkeypatch.setattr(backgrounds, "available", lambda settings: True)
    prompts = []
    monkeypatch.setattr(backgrounds, "generate", lambda settings, prompt: prompts.append(prompt) or _fake_painting())
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()

    options = rina.get("/api/v1/ai/backgrounds").json()
    assert options["available"] is True
    assert {m["key"] for m in options["moods"]} >= {"festive", "minimal"}

    r = rina.post(f"/api/v1/ads/{ad['id']}/ai-background", json={"mood": "festive"})
    assert r.status_code == 200, r.text
    made = r.json()
    assert made["background"].startswith("ai:backgrounds/")
    assert made["status"] == "draft"
    assert "no text" in prompts[0]
    assert "Mustard Oil" not in prompts[0]  # a product name can lead the AI to paint an object
    assert _size(rina, made)[0] == (1200, 630)
    assert rina.get(f"/api/v1/ads/{ad['id']}/background").status_code == 200
    assert karim.get(f"/api/v1/ads/{ad['id']}/background").status_code == 404
    assert karim.post(f"/api/v1/ads/{ad['id']}/ai-background", json={"mood": "festive"}).status_code == 404
    # a made-up background key is refused, and a standard background can be chosen again
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"background": "ai:backgrounds/nothing.jpg"}).status_code == 422
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"background": "teal-wash"}).status_code == 200


@pytest.mark.tc("API-QUOTA-001")
def test_ai_backgrounds_are_off_without_keys_and_limited_per_day(people, monkeypatch):
    from app.core.config import get_settings
    from app.providers import backgrounds

    rina, _ = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()
    monkeypatch.setattr(backgrounds, "available", lambda settings: False)
    assert rina.get("/api/v1/ai/backgrounds").json()["available"] is False
    assert rina.post(f"/api/v1/ads/{ad['id']}/ai-background", json={"mood": "festive"}).status_code == 503

    monkeypatch.setattr(backgrounds, "available", lambda settings: True)
    monkeypatch.setattr(backgrounds, "generate", lambda settings, prompt: _fake_painting())
    limit = get_settings().ai_background_daily_limit
    for _ in range(limit):
        assert rina.post(f"/api/v1/ads/{ad['id']}/ai-background", json={"mood": "nature"}).status_code == 200
    assert rina.post(f"/api/v1/ads/{ad['id']}/ai-background", json={"mood": "nature"}).status_code == 429
    assert rina.post(f"/api/v1/ads/{ad['id']}/ai-background", json={"mood": "nope"}).status_code in (422, 429)


@pytest.mark.tc("API-QUOTA-001")
def test_a_failed_ai_try_does_not_use_up_the_daily_limit(people, monkeypatch):
    from app.db.models import AiUsage
    from app.domain import ai_background
    from app.providers import backgrounds

    rina, _ = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={}).json()
    monkeypatch.setattr(backgrounds, "available", lambda settings: True)

    def broken(settings, prompt):
        raise ai_background.AiBackgroundError("The AI picture service did not answer. Please try again.")

    monkeypatch.setattr(backgrounds, "generate", broken)
    assert rina.post(f"/api/v1/ads/{ad['id']}/ai-background", json={"mood": "luxury"}).status_code == 502
    with SessionLocal() as session:
        assert session.scalars(select(AiUsage.units)).all() == [0]


# ---- rude words and unsuitable photos ----


@pytest.mark.tc("API-PROD-003")
def test_rude_words_are_refused_in_product_brand_and_ad_text(people):
    rina, _ = people
    r = rina.post("/api/v1/brands", json={"name": "Shit Shop"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "inappropriate_text"
    brand = rina.post("/api/v1/brands", json={"name": "Clean Shop"}).json()
    r = rina.post(
        "/api/v1/products", json={"brand_id": brand["id"], "name": "Oil", "description": "this is f*cking good"}
    )
    assert r.status_code == 422
    assert "f*cking" in r.json()["error"]["message"]
    product = _product(rina)
    r = rina.patch(f"/api/v1/products/{product['id']}", json={"key_features": ["nice", "tumi magi"]})
    assert r.status_code == 422
    r = rina.post(f"/api/v1/products/{product['id']}/ads", json={"headline": "What the f*ck"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "inappropriate_text"
    ad = rina.post(f"/api/v1/products/{product['id']}/ads", json={}).json()
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"tagline": "bullshit price"}).status_code == 422
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"post": {"texts": {"facebook": "damn good"}}}).status_code == 422
    assert rina.patch(f"/api/v1/ads/{ad['id']}", json={"tagline": "Fresh and pure"}).status_code == 200


@pytest.mark.tc("API-PROD-011")
def test_an_unsuitable_photo_is_refused_and_not_saved(people, monkeypatch):
    from app.providers import vision

    rina, _ = people
    product = _product(rina, photo=False)
    monkeypatch.setattr(vision, "judge_photo", lambda settings, data: vision.BLOCKED)
    r = rina.post(f"/api/v1/products/{product['id']}/image", files={"file": ("p.png", _png(), "image/png")})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "inappropriate_image"
    assert rina.get(f"/api/v1/products/{product['id']}").json()["image_path"] is None
    brand_id = product["brand_id"]
    r = rina.post(f"/api/v1/brands/{brand_id}/logo", files={"file": ("l.png", _png(), "image/png")})
    assert r.status_code == 422


@pytest.mark.tc("API-PROD-011")
def test_a_photo_that_could_not_be_checked_is_saved_with_a_note(people, monkeypatch):
    from app.providers import vision

    rina, _ = people
    product = _product(rina, photo=False)
    monkeypatch.setattr(vision, "judge_photo", lambda settings, data: vision.FAILED)
    r = rina.post(f"/api/v1/products/{product['id']}/image", files={"file": ("p.png", _png(), "image/png")})
    assert r.status_code == 200
    assert "photo_not_checked" in [w["code"] for w in r.json()["warnings"]]
    monkeypatch.setattr(vision, "judge_photo", lambda settings, data: vision.OK)
    r = rina.post(f"/api/v1/products/{product['id']}/image", files={"file": ("q.png", _png((20, 30, 40)), "image/png")})
    assert r.status_code == 200
    assert "photo_not_checked" not in [w["code"] for w in r.json()["warnings"]]


def _new_ad(client):
    r = client.post(f"/api/v1/products/{_product(client)['id']}/ads", json={})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.mark.tc("API-APPR-001", "REG-002")
def test_approve_needs_a_current_verified_check(people):
    rina, _ = people
    ad = _new_ad(rina)
    r = rina.post(f"/api/v1/ads/{ad['id']}/approve")
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "not_verified"
    assert rina.post(f"/api/v1/ads/{ad['id']}/verify").json()["result"] == "verified"
    r = rina.post(f"/api/v1/ads/{ad['id']}/approve")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["approved"] is True
    assert body["status"] == "approved"

    from app.db import models

    with SessionLocal() as db:
        row = db.get(models.Ad, ad["id"])
        assert row.approved_content_hash == row.content_hash
        assert row.approved_at is not None
        events = [e.action for e in db.query(models.AuditEvent).all()]
    assert "ad_approved" in events


@pytest.mark.tc("API-APPR-001")
def test_an_ad_whose_check_found_a_problem_cannot_be_approved(people):
    rina, _ = people
    ad = rina.post(f"/api/v1/products/{_product(rina)['id']}/ads", json={"headline": "The best oil, guaranteed"}).json()
    assert rina.post(f"/api/v1/ads/{ad['id']}/verify").json()["result"] == "issue_found"
    r = rina.post(f"/api/v1/ads/{ad['id']}/approve")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "not_verified"


@pytest.mark.tc("API-AD-004")
def test_an_edit_after_approval_resets_it(people):
    rina, _ = people
    ad = _new_ad(rina)
    rina.post(f"/api/v1/ads/{ad['id']}/verify")
    assert rina.post(f"/api/v1/ads/{ad['id']}/approve").status_code == 200
    edited = rina.patch(f"/api/v1/ads/{ad['id']}", json={"headline": "A new headline"})
    assert edited.status_code == 200, edited.text
    assert edited.json()["approved"] is False
    assert edited.json()["status"] == "draft"


@pytest.mark.tc("API-APPR-002", "REG-002")
def test_download_is_allowed_only_after_approval(people):
    rina, _ = people
    ad = _new_ad(rina)
    r = rina.get(f"/api/v1/ads/{ad['id']}/download")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "not_approved"
    rina.post(f"/api/v1/ads/{ad['id']}/verify")
    rina.post(f"/api/v1/ads/{ad['id']}/approve")
    r = rina.get(f"/api/v1/ads/{ad['id']}/download")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "image/png"
    assert r.headers["content-disposition"].startswith("attachment")
    assert r.content[:8] == b"\x89PNG\r\n\x1a\n"
    rina.patch(f"/api/v1/ads/{ad['id']}", json={"tagline": "Changed after approval"})
    r = rina.get(f"/api/v1/ads/{ad['id']}/download")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "not_approved"


@pytest.mark.tc("API-APPR-002")
def test_a_download_is_written_to_the_activity_log(people):
    from app.db import models

    rina, _ = people
    ad = _new_ad(rina)
    rina.post(f"/api/v1/ads/{ad['id']}/verify")
    rina.post(f"/api/v1/ads/{ad['id']}/approve")
    assert rina.get(f"/api/v1/ads/{ad['id']}/download").status_code == 200
    with SessionLocal() as db:
        rows = db.query(models.AuditEvent).filter_by(action="ad_downloaded").all()
    assert len(rows) == 1
    assert rows[0].actor_user_id == rina.get("/api/v1/users/me").json()["id"]


@pytest.mark.tc("SEC-AUTHZ-004", "REG-002")
def test_approval_cannot_be_bypassed(people):
    rina, karim = people
    ad = _new_ad(rina)
    assert rina.get(f"/api/v1/ads/{ad['id']}/download").status_code == 409  # unapproved
    rina.post(f"/api/v1/ads/{ad['id']}/verify")
    rina.patch(f"/api/v1/ads/{ad['id']}", json={"headline": "Edited after the check"})
    assert rina.post(f"/api/v1/ads/{ad['id']}/approve").status_code == 409  # stale report
    rina.post(f"/api/v1/ads/{ad['id']}/verify")
    assert karim.post(f"/api/v1/ads/{ad['id']}/approve").status_code == 404  # another user's ad
    assert karim.get(f"/api/v1/ads/{ad['id']}/download").status_code == 404
    assert rina.get(f"/api/v1/ads/{ad['id']}").json()["approved"] is False
