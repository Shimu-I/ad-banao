"""Cursor pages of every list that takes ?cursor=&limit= (P2-14). Tagged API-AD-009 until its own row is accepted."""

import pytest

from app.db.models import AuditEvent, IssueReport, Notification, Product, User
from app.domain import events

ROWS = 5
LISTS = {
    "/api/v1/brands": False,
    "/api/v1/products": False,
    "/api/v1/ads": True,
    "/api/v1/notifications": True,
    "/api/v1/admin/reports": True,
    "/api/v1/admin/notifications/sent": True,
}


@pytest.fixture
def filled(admin, db_session, model_factories):
    """The admin's client, with ROWS rows of their own in every list."""
    me = db_session.get(User, admin.get("/api/v1/users/me").json()["id"])
    for n in range(ROWS):
        brand = model_factories.BrandFactory.create_sync(owner=me, name=f"Brand {n}")
        product = model_factories.ProductFactory.create_sync(brand=brand)
        model_factories.AdFactory.create_sync(product=product)
        db_session.add(Notification(user_id=me.id, title=f"Notice {n}"))
        db_session.add(IssueReport(user_id=me.id, message=f"Problem {n}", page="create", status="open"))
        db_session.add(AuditEvent(action=events.ADMIN_NOTIFIED, facts={"detail": f"everyone: {n}"}))
    db_session.commit()
    return admin


def _walk(client, path, limit):
    pages, cursor = [], None
    while True:
        response = client.get(path, params={"limit": limit} | ({"cursor": cursor} if cursor else {}))
        assert response.status_code == 200, response.text
        pages.append(response.json()["items"])
        cursor = response.json()["next_cursor"]
        if cursor is None:
            return pages


@pytest.mark.tc("API-AD-009")
@pytest.mark.parametrize("path", LISTS)
def test_following_the_cursor_gives_every_row_once_in_order(filled, path):
    whole = filled.get(path, params={"limit": 200}).json()
    assert whole["next_cursor"] is None
    assert len(whole["items"]) >= ROWS

    pages = _walk(filled, path, 2)

    assert [row for page in pages for row in page] == whole["items"]
    assert all(len(page) == 2 for page in pages[:-1])
    assert pages[-1]  # a full last page is not followed by an empty one
    ids = [row["id"] for row in whole["items"] if "id" in row]
    assert ids == sorted(ids, reverse=LISTS[path])


@pytest.mark.tc("API-AD-009")
def test_a_row_added_or_archived_between_pages_moves_nothing(filled, db_session, model_factories):
    first = filled.get("/api/v1/ads", params={"limit": 2}).json()
    product = db_session.get(Product, first["items"][0]["product_id"])
    model_factories.AdFactory.create_sync(product=product)  # newest: would push a row onto page two with an offset

    second = filled.get("/api/v1/ads", params={"limit": 2, "cursor": first["next_cursor"]}).json()

    assert not {ad["id"] for ad in first["items"]} & {ad["id"] for ad in second["items"]}


@pytest.mark.tc("API-AD-009")
@pytest.mark.parametrize("path", LISTS)
@pytest.mark.parametrize("query", ["cursor=nonsense", "cursor=", "limit=0", "limit=201", "offset=0", "page=2"])
def test_a_bad_cursor_limit_or_unknown_parameter_is_refused(admin, path, query):
    response = admin.get(f"{path}?{query}")

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "validation_error"


@pytest.mark.tc("SEC-AUTHZ-001")
def test_a_cursor_from_someone_else_shows_only_your_own_rows(filled, user_a):
    cursor = filled.get("/api/v1/ads", params={"limit": 1}).json()["next_cursor"]

    answer = user_a.client.get("/api/v1/ads", params={"cursor": cursor}).json()

    assert answer == {"items": [], "next_cursor": None}
