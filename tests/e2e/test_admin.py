"""The admin console: secret-word sign-in, search, suspend, CSV export (E2E-ADMIN-001)."""

import pytest
from conftest import ADMIN_EMAIL, ADMIN_SECRET
from pages import AdminLoginPage, AdminPage
from selenium.webdriver.support.ui import WebDriverWait
from support.stack import PASSWORD


@pytest.mark.tc("E2E-ADMIN-001", "REG-021")
@pytest.mark.mobile
def test_admin_suspends_a_user_and_exports_the_list(driver, base_url, stack, steps, download_dir):
    stack.ensure_account(ADMIN_EMAIL, "E2E Admin")  # ADMIN_EMAILS on the stack makes this address an admin
    target = stack.sign_up()
    assert target.get("/users/me").status_code == 200

    AdminLoginPage(driver, base_url).sign_in(ADMIN_EMAIL, PASSWORD, ADMIN_SECRET)
    steps.shot("admin console")
    admin = AdminPage(driver, base_url)
    admin.search(target.email)
    steps.shot("user found")
    admin.open_user(target.email)
    admin.suspend_open_user()
    steps.shot("user suspended")

    admin.wait().until(lambda d: admin.status_of(target.email) == "false")
    refused = target.get("/users/me")
    assert refused.status_code == 403
    assert "suspended" in refused.json()["error"]["message"].lower()

    admin.export_users()
    files = WebDriverWait(driver, 30, poll_frequency=0.3).until(
        lambda d: list(download_dir.glob("*.csv")) if not list(download_dir.glob("*.crdownload")) else False
    )
    steps.shot("CSV downloaded")
    assert target.email in files[0].read_text(encoding="utf-8")
