"""What the gallery and an ad's history ask for: ads by status, and the picture of an earlier version (P4-09).

Tagged API-AD-009, IT-DB-007 and API-APPR-003 until their own rows are accepted.
"""

import pytest

ADS = "/api/v1/ads"


@pytest.fixture(autouse=True)
def _own_folder(api_app, tmp_path):
    """Other tests check that their picture is new to the storage."""
    api_app.state.resources.storage.root = tmp_path


def _ad(seller, **choices):
    response = seller.client.post(f"/api/v1/products/{seller.product['id']}/ads", json=choices)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _listed(seller, **query):
    response = seller.client.get(ADS, params=query)
    assert response.status_code == 200, response.text
    return [(ad["id"], ad["status"]) for ad in response.json()["items"]]


@pytest.fixture
def one_of_each(user_a):
    """An ad in every status, by status."""
    ads = {
        "draft": _ad(user_a),
        "needs_fix": _ad(user_a, headline="Only 99 taka, cures everything"),
        "verified": _ad(user_a),
        "approved": _ad(user_a),
    }
    for status in ("needs_fix", "verified", "approved"):
        assert user_a.client.post(f"{ADS}/{ads[status]}/verify").status_code == 200
    assert user_a.client.post(f"{ADS}/{ads['approved']}/approve").status_code == 200
    return ads


@pytest.mark.tc("API-AD-009", "IT-DB-007", "API-AD-013")
def test_each_status_lists_its_own_ads(user_a, one_of_each):
    for status, ad_id in one_of_each.items():
        assert _listed(user_a, status=status) == [(ad_id, status)]
        assert _listed(user_a, status=status, product_id=user_a.product["id"]) == [(ad_id, status)]
    assert len(_listed(user_a)) == 4


@pytest.mark.tc("API-AD-009", "IT-DB-007", "API-AD-013")
def test_an_edit_moves_an_approved_ad_to_the_drafts(user_a, one_of_each):
    ad_id = one_of_each["approved"]
    assert user_a.client.patch(f"{ADS}/{ad_id}", json={"tagline": "Pure"}).status_code == 200

    assert _listed(user_a, status="approved") == []
    assert _listed(user_a, status="draft") == [(ad_id, "draft"), (one_of_each["draft"], "draft")]


@pytest.mark.tc("API-AD-009", "API-AD-013")
def test_the_ads_of_one_status_come_in_pages(user_a):
    drafts = []
    for _ in range(3):
        drafts.append(_ad(user_a))
        checked = _ad(user_a)  # lies between two drafts, so a page has to skip it
        assert user_a.client.post(f"{ADS}/{checked}/verify").json()["result"] == "verified"

    first = user_a.client.get(ADS, params={"status": "draft", "limit": 2}).json()
    last = user_a.client.get(ADS, params={"status": "draft", "limit": 2, "cursor": first["next_cursor"]}).json()

    assert [[ad["id"] for ad in page["items"]] for page in (first, last)] == [drafts[:0:-1], drafts[:1]]
    assert last["next_cursor"] is None


@pytest.mark.tc("API-AD-009", "API-AD-013")
def test_an_unknown_status_is_refused(user_a):
    response = user_a.client.get(ADS, params={"status": "deleted"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


@pytest.mark.tc("SEC-AUTHZ-001", "API-AD-013")
def test_a_status_shows_only_your_own_ads(user_b, one_of_each):
    assert [_listed(user_b, status=status) for status in one_of_each] == [[], [], [], []]


@pytest.mark.tc("API-APPR-003", "API-APPR-005")
def test_an_earlier_version_keeps_its_picture(user_a):
    ad_id = _ad(user_a, size="fb")
    first = user_a.client.get(f"{ADS}/{ad_id}/image").content
    assert user_a.client.patch(f"{ADS}/{ad_id}", json={"size": "story"}).status_code == 200
    second = user_a.client.get(f"{ADS}/{ad_id}/image").content

    old = user_a.client.get(f"{ADS}/{ad_id}/versions/1/image")
    current = user_a.client.get(f"{ADS}/{ad_id}/versions/2/image")

    assert (old.status_code, old.headers["content-type"], old.content) == (200, "image/png", first)
    assert current.content == second != first
    assert old.headers["cache-control"] == "private, max-age=3600"  # a version never changes


@pytest.mark.tc("API-APPR-003", "API-APPR-005")
def test_a_version_or_picture_that_is_not_there_is_a_404(user_a, api_app):
    ad_id = _ad(user_a)
    missing = user_a.client.get(f"{ADS}/{ad_id}/versions/2/image")
    other = user_a.client.get(f"{ADS}/{ad_id + 1000}/versions/1/image")
    api_app.state.resources.storage.root = api_app.state.resources.storage.root / "empty"
    lost = user_a.client.get(f"{ADS}/{ad_id}/versions/1/image")

    assert [answer.status_code for answer in (missing, other, lost)] == [404, 404, 404]


@pytest.mark.tc("IT-STOR-001", "SEC-AUTHZ-001", "API-APPR-005")
def test_with_a_bucket_the_picture_is_a_short_lived_address(user_a, user_b, api_app, monkeypatch):
    ad_id = _ad(user_a)
    storage = api_app.state.resources.storage
    monkeypatch.setattr(storage, "link", lambda key: f"https://bucket.example.com/{key}?signed", raising=False)
    path = f"{ADS}/{ad_id}/versions/1/image"

    answer = user_a.client.get(path, follow_redirects=False)
    stranger = user_b.client.get(path, follow_redirects=False)

    assert (answer.status_code, answer.headers["cache-control"]) == (307, "private, no-store")
    assert answer.headers["location"].startswith("https://bucket.example.com/ads/")
    assert (stranger.status_code, "location" in stranger.headers) == (404, False)
