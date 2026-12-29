"""A session that ended: the app asks to sign in and returns to the page that was wanted (P4-04)."""

import pytest
from pages import DashboardPage, SignUpPage
from selenium.webdriver.support import expected_conditions as ec


@pytest.mark.tc("E2E-AUTH-007")
@pytest.mark.mobile
def test_an_ended_session_asks_to_sign_in_and_returns_to_the_same_page(driver, base_url, stack, steps):
    account = stack.sign_up()
    page = SignUpPage(driver, base_url)
    page.sign_in(account.email, account.password)
    page.wait_until_done()
    DashboardPage(driver, base_url).wait_loaded()

    driver.delete_cookie("adbanao_session")  # what the browser does when the session is over
    driver.get(f"{base_url}/profile")
    page.wait().until(ec.url_contains("/signin?next="))
    steps.shot("asked to sign in again")
    page.submit_sign_in(account.email, account.password)
    page.wait().until(ec.url_to_be(f"{base_url}/profile"))
    steps.shot("back on the page that was wanted")

    assert driver.current_url == f"{base_url}/profile"
