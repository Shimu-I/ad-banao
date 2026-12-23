"""Script in user data is shown as text, never run (E2E-SEC-001)."""

import pytest
from pages import CreatePage, DashboardPage
from selenium.common.exceptions import NoAlertPresentException
from selenium.webdriver.common.by import By

PAYLOAD = "<img src=x onerror=alert(1)>"


def _no_script_ran(driver) -> None:
    try:
        alert = driver.switch_to.alert
    except NoAlertPresentException:
        alert = None
    assert alert is None, f"an alert opened: {alert.text if alert else ''}"
    assert driver.find_elements(By.CSS_SELECTOR, 'img[src="x"]') == []


@pytest.mark.tc("E2E-SEC-001")
@pytest.mark.mobile
def test_html_in_a_product_name_is_shown_literally(driver, base_url, stack, photo, steps):
    from conftest import sign_in_browser

    account, product = stack.seller(product_name=PAYLOAD, photo=photo)
    ad = account.post(f"/products/{product['id']}/ads", json={})
    assert ad.status_code == 201, ad.text
    sign_in_browser(driver, base_url, account)

    dashboard = DashboardPage(driver, base_url).open().wait_loaded()
    dashboard.visible("ad-card")
    steps.shot("dashboard ads")
    _no_script_ran(driver)
    dashboard.show_tab("prods")
    dashboard.wait().until(lambda _d: dashboard.shown("card-name"))  # the tab fills in a moment after the click
    names = [card.text for card in dashboard.shown("card-name")]
    steps.shot("dashboard products")
    _no_script_ran(driver)
    assert PAYLOAD in names

    create = CreatePage(driver, base_url).open(ad.json()["id"])
    steps.shot("ad opened")
    _no_script_ran(driver)
    assert create.present("product-name").get_attribute("value") == PAYLOAD


NAME_PAYLOAD = "<svg onload=alert(4)>"
DESCRIPTION_PAYLOAD = '"><img src=x onerror=alert(2)>'
HEADLINE_PAYLOAD = "<script>alert(3)</script>"
FORMULA_PAYLOAD = '=HYPERLINK("http://x","y")'


@pytest.mark.tc("SEC-INJ-002", "E2E-SEC-001")
def test_stored_payloads_stay_inert_for_the_seller_and_the_admin(driver, base_url, stack, photo, steps, download_dir):
    import csv

    from conftest import ADMIN_EMAIL, ADMIN_SECRET, sign_in_browser
    from pages import AdminLoginPage, AdminPage
    from selenium.webdriver.support.ui import WebDriverWait
    from support.stack import PASSWORD

    stack.ensure_account(ADMIN_EMAIL, "E2E Admin")
    named = stack.sign_up(name=f"{FORMULA_PAYLOAD}{NAME_PAYLOAD}")
    account, product = stack.seller(product_name=PAYLOAD, photo=photo)
    assert account.patch(f"/products/{product['id']}", json={"description": DESCRIPTION_PAYLOAD}).status_code == 200
    ad = account.post(f"/products/{product['id']}/ads", json={}).json()
    extra = {"id": "x1", "text": FORMULA_PAYLOAD + PAYLOAD, "x": 10, "y": 10, "w": 40, "fs": 3}
    edited = account.patch(f"/ads/{ad['id']}", json={"headline": HEADLINE_PAYLOAD, "layout": {"extras": [extra]}})
    assert edited.status_code == 200, edited.text

    sign_in_browser(driver, base_url, account)
    DashboardPage(driver, base_url).open().wait_loaded().visible("ad-card")
    _no_script_ran(driver)
    create = CreatePage(driver, base_url).open(edited.json()["id"])
    steps.shot("ad with payloads")
    _no_script_ran(driver)
    assert create.piece_text("headline") == HEADLINE_PAYLOAD

    AdminLoginPage(driver, base_url).sign_in(ADMIN_EMAIL, PASSWORD, ADMIN_SECRET)
    admin = AdminPage(driver, base_url)
    admin.go_users()
    admin.type("user-search", HEADLINE_PAYLOAD)  # a payload in the search box is only text, too
    _no_script_ran(driver)
    admin.search(named.email)
    steps.shot("admin row with payload name")
    _no_script_ran(driver)
    assert f"{FORMULA_PAYLOAD}{NAME_PAYLOAD}" in admin.rows()[0].text
    admin.open_user(named.email)
    _no_script_ran(driver)

    admin.export_users()
    files = WebDriverWait(driver, 30, poll_frequency=0.3).until(
        lambda d: list(download_dir.glob("*.csv")) if not list(download_dir.glob("*.crdownload")) else False
    )
    rows = list(csv.DictReader(files[0].read_text(encoding="utf-8").splitlines()))
    row = next(row for row in rows if row["email"] == named.email)
    assert row["name"] == f"'{FORMULA_PAYLOAD}{NAME_PAYLOAD}"  # a spreadsheet shows it as text, never runs it
