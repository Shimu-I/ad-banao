"""The P0* journeys from docs/testing/e2e-selenium.md: sign up, sign in/out, first ad, verify-approve-download, and
an edit that cancels approval. Minimal versions for the demo; P1-15 expands them."""

import hashlib
import http.cookiejar
import os
import time
import urllib.request

import pytest
from pages import CreatePage, DashboardPage, HomePage, SignUpPage
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.ui import WebDriverWait

PASSWORD = "blue-River-42"


def _signed_up(driver, base_url, email, steps) -> None:
    page = SignUpPage(driver, base_url)
    page.sign_up(email, PASSWORD)
    steps.shot("sign up form sent")
    page.wait_until_done()
    steps.shot("account ready")


RECORD_CREATED_AD = """
const realFetch = window.fetch;
window.fetch = (input, init) => realFetch(input, init).then(r => {
  if (init && init.method === 'POST' && /\\/products\\/\\d+\\/ads$/.test(String(input))) r.clone().json().then(a => { window.__createdAd = a; });
  return r;
});
"""


def _first_ad(driver, base_url, photo, steps) -> CreatePage:
    create = CreatePage(driver, base_url).open()
    driver.execute_script(RECORD_CREATED_AD)  # keeps the server's answer to "create ad", before the page checks it
    steps.shot("create page")
    create.fill_product("Shonar Gram", "Mustard Oil", "285", photo)
    steps.shot("product filled in")
    create.create_ad()
    steps.shot("ad created")
    return create


def _download_bytes(driver, base_url, ad_id) -> bytes:
    """GET /ads/{id}/download with the browser's own session cookie."""
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    cookie = "; ".join(f"{c['name']}={c['value']}" for c in driver.get_cookies())
    request = urllib.request.Request(f"{base_url}/api/v1/ads/{ad_id}/download", headers={"Cookie": cookie})
    with opener.open(request, timeout=30) as response:
        return response.read()


@pytest.mark.tc("E2E-AUTH-001")
def test_sign_up(driver, base_url, new_email, steps):
    _signed_up(driver, base_url, new_email, steps)
    home = HomePage(driver, base_url)
    assert home.account_name() == new_email.split("@")[0]
    steps.shot("header shows the name")
    home.go_to_dashboard()
    dashboard = DashboardPage(driver, base_url).wait_loaded()
    steps.shot("dashboard")
    assert dashboard.account_name() == new_email.split("@")[0]


@pytest.mark.tc("E2E-AUTH-002")
def test_sign_in_and_sign_out(driver, base_url, new_email, steps):
    _signed_up(driver, base_url, new_email, steps)
    driver.delete_all_cookies()
    page = SignUpPage(driver, base_url)
    page.sign_in(new_email, PASSWORD)
    steps.shot("sign in form sent")
    page.wait_until_done()
    dashboard = DashboardPage(driver, base_url)
    dashboard.open().wait_loaded()
    steps.shot("dashboard")
    dashboard.sign_out()
    steps.shot("signed out, home")
    assert driver.current_url.split("#")[0].endswith("/next/")
    dashboard.open()
    WebDriverWait(driver, 30).until(ec.url_contains("#signin"))
    steps.shot("dashboard asks to sign in")


@pytest.mark.tc("E2E-AD-001")
def test_first_ad(driver, base_url, new_email, photo, steps):
    _signed_up(driver, base_url, new_email, steps)
    create = _first_ad(driver, base_url, photo, steps)
    assert create.visible("ad-canvas").is_displayed()
    assert "written by AI" in create.ai_note()
    created = WebDriverWait(driver, 10).until(lambda d: d.execute_script("return window.__createdAd"))
    assert created["status"] == "draft"
    steps.shot("ad with AI text")


@pytest.mark.tc("E2E-AD-003")
def test_verify_approve_download(driver, base_url, new_email, photo, steps, download_dir):
    _signed_up(driver, base_url, new_email, steps)
    create = _first_ad(driver, base_url, photo, steps)
    create.wait_check_result("verified")
    checks = create.checks()
    assert checks and all(result == "verified" for _, result in checks)
    steps.shot("checks verified")
    create.wait_enabled("approve")
    assert not create.is_enabled("download")  # Download only after approval
    create.approve()
    steps.shot("approved")
    create.download()
    files = WebDriverWait(driver, 30, poll_frequency=0.3).until(
        lambda d: list(download_dir.glob("*.png")) if not list(download_dir.glob("*.crdownload")) else False
    )
    data = files[0].read_bytes()
    steps.shot("downloaded")
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 10_000
    assert hashlib.sha256(data).hexdigest() == hashlib.sha256(_download_bytes(driver, base_url, create.ad_id())).hexdigest()


@pytest.mark.tc("E2E-AD-004")
def test_edit_cancels_approval(driver, base_url, new_email, photo, steps):
    _signed_up(driver, base_url, new_email, steps)
    create = _first_ad(driver, base_url, photo, steps)
    create.wait_check_result("verified")
    create.approve()
    steps.shot("approved")
    create.edit_tagline("Changed after approval")
    assert "Approval cancelled" in create.wait_toast("Approval cancelled")
    steps.shot("approval cancelled")
    assert not create.is_enabled("download")
    assert create.present("approve").text != "Approved"


@pytest.mark.tc("E2E-SMOKE-001")
def test_live_smoke(driver, base_url, steps):
    email, password = os.environ.get("SMOKE_EMAIL"), os.environ.get("SMOKE_PASSWORD")
    if not (email and password):
        pytest.skip("live smoke only: set SMOKE_EMAIL and SMOKE_PASSWORD (never in a file)")
    urllib.request.urlopen(f"{base_url}/health", timeout=90)  # wake the free server first
    started = time.monotonic()
    page = SignUpPage(driver, base_url)
    page.sign_in(email, password)
    page.wait_until_done()
    steps.shot("signed in")
    dashboard = DashboardPage(driver, base_url)
    page_started = time.monotonic()
    dashboard.open().wait_loaded()
    assert time.monotonic() - page_started < 5
    steps.shot("dashboard")
    page_started = time.monotonic()
    dashboard.open_latest_ad()
    CreatePage(driver, base_url).visible("saved-picture")
    assert time.monotonic() - page_started < 5
    steps.shot("latest ad")
    dashboard.open().wait_loaded()
    dashboard.sign_out()
    steps.shot("signed out")
    assert time.monotonic() - started < 60
