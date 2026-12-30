"""With a bucket, pictures are answered with a short-lived address, after the same access checks (P7-01)."""

import pytest

from tests.api.conftest import photo_bytes

BUCKET = "https://bucket.example.com/"


@pytest.fixture
def linked(api_app, monkeypatch):
    """The app's storage, answering like a bucket."""
    storage = api_app.state.resources.storage
    monkeypatch.setattr(storage, "link", lambda key: f"{BUCKET}{key}?signed", raising=False)
    return storage


def _never(key):
    raise AssertionError(f"the app read {key} itself")


def _pictures(seller):
    upload = {"file": ("p.jpg", photo_bytes(), "image/jpeg")}
    brand = f"/api/v1/brands/{seller.brand['id']}/logo"
    assert seller.client.post(brand, files=upload).status_code == 200
    assert seller.client.post("/api/v1/users/me/avatar", files=upload).status_code == 200
    ad = seller.client.post(f"/api/v1/products/{seller.product['id']}/ads", json={}).json()["id"]
    return {
        f"/api/v1/products/{seller.product['id']}/photo": "products/",
        brand: "brands/",
        "/api/v1/users/me/avatar": "avatars/",
        f"/api/v1/ads/{ad}/image": "ads/",
    }


@pytest.mark.tc("IT-STOR-001", "API-IMG-001")
def test_every_picture_is_a_redirect_that_is_never_kept(user_a, admin, linked, monkeypatch):
    pictures = _pictures(user_a)
    monkeypatch.setattr(linked, "get", _never)
    answers = {path: user_a.client.get(path, follow_redirects=False) for path in pictures}
    ad = next(path for path in pictures if path.endswith("/image"))
    answers[ad.replace("/ads/", "/admin/ads/")] = admin.get(ad.replace("/ads/", "/admin/ads/"), follow_redirects=False)

    for path, answer in answers.items():
        assert answer.status_code == 307, path
        assert answer.headers["location"].startswith(BUCKET + pictures.get(path, "ads/")), path
        assert answer.headers["cache-control"] == "private, no-store", path


@pytest.mark.tc("SEC-AUTHZ-001", "API-IMG-001")
def test_someone_elses_picture_gets_no_address(user_a, user_b, linked):
    for path in _pictures(user_a):
        if "/me/" not in path:
            answer = user_b.client.get(path, follow_redirects=False)
            assert (answer.status_code, "location" in answer.headers) == (404, False), path


@pytest.mark.tc("IT-STOR-001")
def test_a_download_still_comes_from_the_app(user_a, linked):
    ad = next(path for path in _pictures(user_a) if path.endswith("/image")).removesuffix("/image")

    refused = user_a.client.get(f"{ad}/download", follow_redirects=False)
    assert user_a.client.post(f"{ad}/verify").json()["result"] == "verified"
    assert user_a.client.post(f"{ad}/approve").status_code == 200
    approved = user_a.client.get(f"{ad}/download", follow_redirects=False)

    assert refused.json()["error"]["code"] == "not_approved"
    assert (approved.status_code, approved.content[:4]) == (200, b"\x89PNG")
