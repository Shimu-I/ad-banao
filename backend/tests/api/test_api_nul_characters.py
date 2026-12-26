"""A NUL character in any text is refused with 422, never a database error (REG-031, found by API-FUZZ-002)."""

import pytest

BAD = "a\x00b"


@pytest.mark.tc("REG-031")
@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/v1/brands", {"name": BAD}),
        ("POST", "/api/v1/brands", {"name": "Fine", "tone_notes": BAD}),
        ("POST", "/api/v1/products", {"brand_id": 1, "name": "Fine", "key_features": ["ok", BAD]}),
        ("POST", "/api/v1/products", {"brand_id": 1, "name": "Fine", "specs": {BAD: "x"}}),
        ("POST", "/api/v1/reports", {"message": f"{BAD} long enough"}),
        ("PATCH", "/api/v1/users/me", {"display_name": BAD}),
        ("POST", "/api/v1/admin/notifications", {"title": BAD}),
        ("GET", "/api/v1/admin/users?q=%00", None),
    ],
)
def test_a_nul_character_is_refused(admin, method, path, body):
    response = admin.request(method, path, json=body)

    assert response.status_code == 422, response.text
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert "NUL" in error["details"][0]["msg"]


@pytest.mark.tc("REG-031")
def test_the_typed_out_escape_is_ordinary_text(user_a):
    response = user_a.client.post("/api/v1/brands", json={"name": r"a\u0000b"})

    assert response.status_code == 201
    assert response.json()["name"] == r"a\u0000b"
