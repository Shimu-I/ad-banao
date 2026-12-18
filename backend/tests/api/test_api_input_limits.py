"""Numbers too big for the database are refused with 422, never a 500 (REG-014, found by API-FUZZ-001)."""

import pytest

TOO_BIG = 2_147_483_648  # one more than the largest 32-bit INTEGER id in PostgreSQL
HUGE = 9_223_372_036_854_775_808  # one more than SQLite's largest INTEGER


@pytest.mark.tc("REG-014")
@pytest.mark.parametrize("number", [TOO_BIG, HUGE], ids=["int32", "int64"])
@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/brands/{n}",
        "/api/v1/products/{n}",
        "/api/v1/ads/{n}",
        "/api/v1/products?brand_id={n}",
        "/api/v1/ads?product_id={n}",
        "/api/v1/brands?offset={n}",
        "/api/v1/products?offset={n}",
        "/api/v1/ads?offset={n}",
    ],
)
def test_an_out_of_range_number_is_refused(user_a, path, number):
    response = user_a.client.get(path.format(n=number))

    assert response.status_code == 422, response.text


@pytest.mark.tc("REG-014")
@pytest.mark.parametrize(
    "path",
    ["/api/v1/admin/users/{n}", "/api/v1/admin/activity?user_id={n}", "/api/v1/admin/export/activity.csv?user_id={n}"],
)
def test_an_out_of_range_user_id_is_refused(admin, path):
    assert admin.get(path.format(n=HUGE)).status_code == 422


@pytest.mark.tc("REG-014")
def test_an_out_of_range_brand_id_in_a_body_is_refused(user_a):
    response = user_a.client.post("/api/v1/products", json={"brand_id": HUGE, "name": "Ghee", "price": 900})

    assert response.status_code == 422
