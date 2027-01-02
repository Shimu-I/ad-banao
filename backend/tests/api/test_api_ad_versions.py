"""Every edit is a new version, and an approval belongs to one of them (P3-07, ADR 0011)."""

import pytest
from sqlalchemy import func, select

from app.db.models import Ad, AdApproval, AdPostText, AdRender, AdVersion, File, VerificationRun
from app.domain.check_rules import RULES, RULESET_VERSION
from app.rendering.scene import RENDERER_VERSION
from tests.api.conftest import PASSWORD

ADS = "/api/v1/ads"


@pytest.fixture(autouse=True)
def _own_folder(api_app, tmp_path):
    """Other tests check that their picture is new to the storage."""
    api_app.state.resources.storage.root = tmp_path


def _ad(seller, **choices):
    response = seller.client.post(f"/api/v1/products/{seller.product['id']}/ads", json=choices)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _edit(seller, ad_id, **changes):
    response = seller.client.patch(f"{ADS}/{ad_id}", json=changes)
    assert response.status_code == 200, response.text
    return response.json()


def _approve(seller, ad_id):
    assert seller.client.post(f"{ADS}/{ad_id}/verify").json()["result"] == "verified"
    response = seller.client.post(f"{ADS}/{ad_id}/approve")
    assert response.status_code == 200, response.text


def _history(seller, ad_id, **query):
    response = seller.client.get(f"{ADS}/{ad_id}/versions", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def _flags(history):
    return [(one["version_no"], one["approved"], one["current"]) for one in history["items"]]


@pytest.mark.tc("API-APPR-003")
def test_an_approval_belongs_to_its_version(user_a):
    ad_id = _ad(user_a)
    _edit(user_a, ad_id, headline="Pure and fresh")
    _approve(user_a, ad_id)
    _edit(user_a, ad_id, headline="Fresh and pure")

    download = user_a.client.get(f"{ADS}/{ad_id}/download")
    history = _history(user_a, ad_id)

    assert download.status_code == 409
    assert download.json()["error"]["code"] == "not_approved"
    assert _flags(history) == [(3, False, True), (2, True, False), (1, False, False)]
    assert [one["headline"] for one in history["items"][:2]] == ["Fresh and pure", "Pure and fresh"]
    assert [one["approved_at"] is not None for one in history["items"]] == [False, True, False]


@pytest.mark.tc("API-AD-004")
def test_an_edit_leaves_the_earlier_version_as_it_was(user_a, db_session):
    ad_id = _ad(user_a, size="fb")
    first = db_session.get_one(Ad, ad_id).current_version
    before = (dict(first.scene), first.content_hash, first.render.storage_key)

    _edit(user_a, ad_id, size="story", post={"texts": {"facebook": "Hello", "other": "Hi", "whatsapp": " "}})
    db_session.expire_all()

    ad = db_session.get_one(Ad, ad_id)
    old, new = db_session.scalars(select(AdVersion).order_by(AdVersion.version_no))
    assert (dict(old.scene), old.content_hash, old.render.storage_key) == before
    assert (new.version_no, new.parent_version_id, ad.current_version_id) == (2, old.id, new.id)
    assert (new.created_by, new.workspace_id) == (user_a.user["id"], ad.workspace_id)
    assert (new.scene_schema_version, new.renderer_version, new.copy_source) == (1, RENDERER_VERSION, "basic")
    sizes = db_session.execute(select(AdRender.ad_version_id, AdRender.size).order_by(AdRender.ad_version_id)).all()
    assert sizes == [(old.id, "fb"), (new.id, "story")]
    posts = db_session.execute(select(AdPostText.ad_version_id, AdPostText.platform, AdPostText.body)).all()
    assert posts == [(new.id, "facebook", "Hello")]  # blank texts and platforms we do not know stay in the scene


@pytest.mark.tc("API-APPR-003")
def test_going_back_makes_a_new_version_that_needs_its_own_check_and_approval(user_a, db_session):
    ad_id = _ad(user_a, headline="First words")
    _approve(user_a, ad_id)
    picture = user_a.client.get(f"{ADS}/{ad_id}/image").content
    _edit(user_a, ad_id, headline="Second words", size="ig")

    reverted = user_a.client.post(f"{ADS}/{ad_id}/versions/1/revert")

    assert reverted.status_code == 200, reverted.text
    body = reverted.json()
    assert (body["headline"], body["size"], body["status"], body["approved"]) == ("First words", "fb", "draft", False)
    assert _flags(_history(user_a, ad_id)) == [(3, False, True), (2, False, False), (1, True, False)]
    assert user_a.client.get(f"{ADS}/{ad_id}/image").content == picture
    # Version 1 was checked and approved with the very same content, but this is another version.
    assert user_a.client.get(f"{ADS}/{ad_id}/verification").json()["current"] is False
    assert user_a.client.post(f"{ADS}/{ad_id}/approve").json()["error"]["code"] == "not_verified"
    assert user_a.client.get(f"{ADS}/{ad_id}/download").status_code == 409
    _approve(user_a, ad_id)
    assert user_a.client.get(f"{ADS}/{ad_id}/download").content == picture
    versions = db_session.scalars(select(AdVersion).order_by(AdVersion.version_no)).all()
    assert (versions[2].parent_version_id, versions[2].scene) == (versions[0].id, versions[0].scene)
    assert db_session.scalar(select(func.count(AdApproval.id))) == 2


@pytest.mark.tc("API-APPR-003")
def test_going_back_to_nothing_or_to_the_current_version_is_refused(user_a):
    ad_id = _ad(user_a)
    _approve(user_a, ad_id)

    missing = user_a.client.post(f"{ADS}/{ad_id}/versions/2/revert")
    current = user_a.client.post(f"{ADS}/{ad_id}/versions/1/revert")

    assert (missing.status_code, current.status_code) == (404, 409)
    assert _flags(_history(user_a, ad_id)) == [(1, True, True)]  # the approval is still there


@pytest.mark.tc("API-APPR-003")
def test_the_history_comes_in_pages_newest_first(user_a):
    ad_id = _ad(user_a)
    other = _ad(user_a)
    for number in range(4):
        _edit(user_a, ad_id, tagline=f"Line {number}")
        _edit(user_a, other, tagline=f"Line {number}")

    first = _history(user_a, ad_id, limit=2)
    second = _history(user_a, ad_id, limit=2, cursor=first["next_cursor"])
    last = _history(user_a, ad_id, limit=2, cursor=second["next_cursor"])

    numbers = [[one["version_no"] for one in page["items"]] for page in (first, second, last)]
    assert numbers == [[5, 4], [3, 2], [1]]
    assert last["next_cursor"] is None


@pytest.mark.tc("SEC-AUTHZ-001")
def test_the_history_of_another_workspace_looks_missing(user_a, user_b):
    ad_id = _ad(user_a)
    _edit(user_a, ad_id, headline="Changed")

    assert user_b.client.get(f"{ADS}/{ad_id}/versions").status_code == 404
    assert user_b.client.post(f"{ADS}/{ad_id}/versions/1/revert").status_code == 404
    assert len(_history(user_a, ad_id)["items"]) == 2


@pytest.mark.tc("API-APPR-001")
def test_the_approval_says_who_and_a_second_click_keeps_the_first(user_a, db_session):
    ad_id = _ad(user_a)
    _approve(user_a, ad_id)
    first = db_session.scalars(select(AdApproval)).one()
    known = (first.id, first.approved_by, first.approved_at)

    assert user_a.client.post(f"{ADS}/{ad_id}/approve").status_code == 200
    db_session.expire_all()

    again = db_session.scalars(select(AdApproval)).one()
    assert (again.id, again.approved_by, again.approved_at) == known
    assert again.approved_by == user_a.user["id"]


@pytest.mark.tc("API-AD-004")
def test_deleting_the_account_removes_the_history_and_its_pictures(user_a, api_app, db_session):
    ad_id = _ad(user_a)
    _edit(user_a, ad_id, size="story")
    _approve(user_a, ad_id)
    keys = db_session.scalars(select(File.storage_key)).all()

    gone = user_a.client.post("/api/v1/users/me/delete", json={"password": PASSWORD})

    assert gone.status_code == 204, gone.text
    for model in (Ad, AdVersion, AdRender, AdPostText, AdApproval, File):
        assert db_session.scalar(select(func.count()).select_from(model)) == 0
    assert len(keys) == 3  # the photo and two drawings
    assert not [key for key in keys if api_app.state.resources.storage.exists(key)]


@pytest.mark.tc("API-VER-001", "IT-DB-007")
def test_a_check_is_kept_as_a_run_that_names_its_rules(user_a, db_session):
    ad_id = _ad(user_a)

    answer = user_a.client.post(f"{ADS}/{ad_id}/verify").json()

    run = db_session.scalars(select(VerificationRun)).one()
    assert (run.ad_version_id, run.outcome.value) == (db_session.get_one(Ad, ad_id).current_version_id, "verified")
    assert run.ruleset_version == RULESET_VERSION
    assert run.started_at <= run.finished_at
    # This ad has no price before, no offer with a last day and no logo, so the three rules about those say nothing.
    expected = [
        "price_matches",
        "claims_supported",
        "brand_name_matches",
        "photo_unchanged",
        "text_contrast",
        "text_size",
        "calm_background",
        "text_off_product",
        "safe_zone",
        "text_share",
        "product_pixels",
    ]
    modules = {rule.code: rule.module for rule in RULES}
    assert [finding.rule_code for finding in run.findings] == expected
    assert [check["module"] for check in answer["checks"]] == [modules[code] for code in expected]


@pytest.mark.tc("API-VER-002")
def test_a_failed_check_takes_the_approval_back_and_the_status_follows(user_a, db_session):
    ad_id = _ad(user_a)
    _approve(user_a, ad_id)
    assert user_a.client.get(f"{ADS}/{ad_id}").json()["status"] == "approved"

    changed = user_a.client.patch(f"/api/v1/products/{user_a.product['id']}", json={"price": "999"})
    assert changed.status_code == 200, changed.text
    assert user_a.client.post(f"{ADS}/{ad_id}/verify").json()["result"] == "issue_found"

    ad = user_a.client.get(f"{ADS}/{ad_id}").json()
    listed = user_a.client.get(ADS).json()["items"][0]
    assert (ad["status"], ad["approved"], listed["status"]) == ("needs_fix", False, "needs_fix")
    assert db_session.scalar(select(func.count(AdApproval.id))) == 0
