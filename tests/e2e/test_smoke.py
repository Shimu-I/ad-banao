"""Post-deploy smoke against the live site (E2E-SMOKE-001): needs SMOKE_EMAIL and SMOKE_PASSWORD."""

import os
import time
import urllib.request

import pytest
from pages import CreatePage, DashboardPage, SignUpPage


@pytest.mark.tc("E2E-SMOKE-001")
@pytest.mark.readonly
def test_live_smoke(driver, base_url, steps):
    email, password = os.environ.get("SMOKE_EMAIL"), os.environ.get("SMOKE_PASSWORD")
    if not (email and password):
        pytest.skip("live smoke only: set SMOKE_EMAIL and SMOKE_PASSWORD (never in a file)")
    urllib.request.urlopen(f"{base_url}/health", timeout=90)  # wake the free server first  # noqa: S310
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
