"""Admin and health cases (docs/testing/api.md, API-ADMIN-001..003, API-HEALTH-002)."""

import csv
import io

import pytest

from tests.api.conftest import sign_up, unique_email

USERS = "/api/v1/admin/users"


@pytest.mark.tc("API-ADMIN-001")
def test_the_user_list_filters_and_pages(admin, new_client):
    for name in ("filter-one", "filter-two", "other"):
        sign_up(new_client(), unique_email(name), name)

    found = admin.get(USERS, params={"q": "filter-"})
    admins = admin.get(USERS, params={"role": "admin"})
    first_page = admin.get(USERS, params={"per_page": 2, "page": 1})

    assert found.status_code == 200
    assert {row["email"].split("+")[0] for row in found.json()["items"]} == {"filter-one", "filter-two"}
    assert {row["role"] for row in admins.json()["items"]} == {"admin"}
    assert len(first_page.json()["items"]) == 2
    assert first_page.json()["total"] >= 4


@pytest.mark.tc("API-ADMIN-002")
def test_the_last_admin_cannot_be_demoted(admin):
    me = admin.get("/api/v1/users/me").json()

    response = admin.patch(f"{USERS}/{me['id']}", json={"role": "user"})

    assert response.status_code == 409


@pytest.mark.tc("API-ADMIN-003")
def test_csv_export_defuses_formulas(admin, new_client):
    sign_up(new_client(), unique_email("formula"), '=HYPERLINK("http://evil.example","x")')

    response = admin.get("/api/v1/admin/export/users.csv")

    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text)))
    cells = [cell for row in rows for cell in row if "HYPERLINK" in cell]
    assert cells
    assert all(cell.startswith("'") for cell in cells)


@pytest.mark.tc("API-HEALTH-002")
@pytest.mark.readonly
def test_provider_status_names_providers_and_leaks_nothing(anonymous):
    response = anonymous.get("/health/providers")

    assert response.status_code == 200
    text = response.text.lower()
    for secret in ("key", "token", "secret", "password", "traceback"):
        assert secret not in text, secret
    body = response.json()
    assert all(isinstance(value, (bool, str, int, list, dict, type(None))) for value in body.values())
