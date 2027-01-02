"""The answers of the API carry the code and the values of their sentences (P6-09)."""

import pytest
from fastapi.testclient import TestClient

from app.domain.sentences import FINDINGS
from tests.api.conftest import photo_bytes

BRANDS = "/api/v1/brands"


def _words(response, status):
    assert response.status_code == status, response.text
    return response.json()["error"]["words"]


def test_a_refusal(user_a):
    assert _words(user_a.client.get(f"{BRANDS}/999999"), 404) == {"code": "missing.brand", "values": {}}


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [
        ("GET", "/api/v1/users/me", 401, "auth.not_signed_in"),
        ("GET", "/api/v1/no-such-route", 404, "http.404"),
        ("DELETE", "/health", 405, "http.405"),
    ],
)
def test_refusals_of_the_framework_and_the_sign_in(api_app, method, path, status, code):
    assert _words(TestClient(api_app).request(method, path), status)["code"] == code


def test_a_forged_request(user_a):
    forged = user_a.client.post(BRANDS, json={"name": "x"}, headers={"X-CSRF-Token": "wrong"})

    assert _words(forged, 403)["code"] == "form.not_our_page"


def test_each_problem_of_a_form(user_a):
    product = {"brand_id": user_a.brand["id"], "name": "", "price": "12,99", "unit": "5 boxes"}
    response = user_a.client.post("/api/v1/products", json=product)

    assert _words(response, 422) == {"code": "form.invalid", "values": {}}
    problems = response.json()["error"]["details"]
    assert problems
    assert all(problem["words"] for problem in problems)
    missing = user_a.client.post("/api/v1/products", json={}).json()["error"]["details"]
    assert missing[0]["words"] == {"code": "invalid.missing", "values": {}}


def test_a_sentence_inside_a_sentence(user_a):
    product = {"brand_id": user_a.brand["id"], "name": "Tea", "price": "12,99"}
    problem = user_a.client.post("/api/v1/products", json=product).json()["error"]["details"][0]

    assert problem["words"]["code"] == "form.field_problem"
    assert problem["words"]["values"]["problem"] == {
        "code": "price.ambiguous_comma",
        "values": {"written": "12,99"},
    }


def test_what_a_product_still_needs(user_a):
    product = user_a.client.post("/api/v1/products", json={"brand_id": user_a.brand["id"], "name": "No price"}).json()
    refused = user_a.client.post(f"/api/v1/products/{product['id']}/ads", json={})

    assert _words(refused, 422)["code"] == "ad.product_not_ready"
    codes = {issue["words"]["code"] for issue in refused.json()["error"]["details"]["issues"]}
    assert {"profile.missing_price", "profile.no_photo"} <= codes


def test_a_plain_answer(api_app):
    answer = TestClient(api_app).post("/api/v1/auth/password/forgot", json={"email": "nobody@example.com"})

    assert answer.json()["words"] == {"code": "auth.reset_sent", "values": {}}


def test_what_a_check_did_not_look_at(user_a):
    ad = user_a.client.post(f"/api/v1/products/{user_a.product['id']}/ads", json={}).json()
    report = user_a.client.post(f"/api/v1/ads/{ad['id']}/verify").json()

    assert [words["code"] for words in report["not_checked_words"]] == ["ad.words_not_read_back"]
    assert all(check["code"] in FINDINGS for check in report["checks"])


def test_a_remark_about_a_photo(user_a):
    upload = {"file": ("p.jpg", photo_bytes((400, 400)), "image/jpeg")}
    answer = user_a.client.post(f"/api/v1/products/{user_a.product['id']}/image", files=upload).json()

    assert answer["warnings"][0]["words"]["code"] == "image.low_resolution"
    assert answer["warnings"][0]["words"]["values"]["width"] == 400


def test_notifications_of_the_site_and_of_a_person(user_a, admin):
    report = user_a.client.post("/api/v1/reports", json={"message": "The button does nothing.", "page": "create"})
    assert report.status_code == 201, report.text
    for reply in ("", "Please try again."):
        admin.post(f"/api/v1/admin/reports/{report.json()['id']}/resolve", json={"reply": reply})
    told = admin.get("/api/v1/notifications").json()["items"][0]
    answered, thanked = user_a.client.get("/api/v1/notifications").json()["items"][:2]

    assert told["title_words"] == {"code": "notice.new_report", "values": {}}
    assert told["body_words"] is None
    assert answered["title_words"]["code"] == thanked["title_words"]["code"] == "notice.report_looked_at"
    assert (answered["body"], answered["body_words"]) == ("Please try again.", None)
    assert thanked["body_words"]["code"] == "notice.report_thanks"
