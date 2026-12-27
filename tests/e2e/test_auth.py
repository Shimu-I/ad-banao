"""Sign up with the emailed code, sign in and out, wrong password, disposable address, password reset (E2E-AUTH-001..004, 006)."""

import pytest
from pages import DashboardPage, HomePage, PasswordResetPage, SignUpPage
from selenium.webdriver.support import expected_conditions as ec
from support.stack import PASSWORD


@pytest.mark.tc("E2E-AUTH-001")
@pytest.mark.mobile
def test_sign_up_waits_for_the_emailed_code(driver, base_url, stack, new_email_address, steps):
    page = SignUpPage(driver, base_url)
    page.sign_up(new_email_address, PASSWORD)
    steps.shot("sign up form sent")
    page.visible("signup-code")
    steps.shot("asked for the emailed code")
    # no account exists yet: the address cannot sign in until the code is typed
    assert (
        stack.client().post("/api/v1/auth/login", json={"email": new_email_address, "password": PASSWORD}).status_code
        == 401
    )

    page.type("signup-code", "000000" if stack.latest_code(new_email_address) != "000000" else "111111")
    page.click("signup-code-submit")
    assert "not right" in page.code_error()
    steps.shot("wrong code refused")

    page.confirm_code(stack.latest_code(new_email_address))
    page.wait_until_done()
    steps.shot("account ready")
    HomePage(driver, base_url).go_to_dashboard()
    dashboard = DashboardPage(driver, base_url)
    dashboard.wait_loaded()
    steps.shot("dashboard, email already confirmed")

    assert "/next/dashboard" in driver.current_url
    assert not dashboard.shown("email-gate")
    assert dashboard.account_name() == new_email_address.split("@")[0]


@pytest.mark.tc("E2E-AUTH-002")
@pytest.mark.mobile
def test_sign_in_and_sign_out(driver, base_url, stack, steps):
    account = stack.sign_up()
    page = SignUpPage(driver, base_url)
    page.sign_in(account.email, account.password)
    steps.shot("sign in form sent")
    page.wait_until_done()
    dashboard = DashboardPage(driver, base_url)
    dashboard.open().wait_loaded()
    steps.shot("dashboard")

    dashboard.sign_out()
    steps.shot("signed out, home")
    assert driver.current_url.split("#")[0].endswith("/next/")
    dashboard.open()
    dashboard.wait().until(ec.url_contains("/next/signin"))
    steps.shot("dashboard asks to sign in")


@pytest.mark.tc("E2E-AUTH-003")
@pytest.mark.mobile
def test_wrong_password_and_unknown_email_get_the_same_message(driver, base_url, stack, new_email_address, steps):
    account = stack.sign_up()
    page = SignUpPage(driver, base_url)

    page.sign_in(account.email, "wrong-Password-9")
    wrong_password = page.sign_in_error()
    wrong_fields = page.field_states()
    steps.shot("wrong password")
    page.sign_in(new_email_address, "wrong-Password-9")
    unknown_email = page.sign_in_error()
    unknown_fields = page.field_states()
    steps.shot("unknown email")

    assert wrong_password == unknown_email == "Incorrect email or password."
    assert wrong_fields == unknown_fields  # no field is marked as the wrong one
    assert wrong_fields["signin-email"] == wrong_fields["signin-password"]


@pytest.mark.tc("E2E-AUTH-004")
@pytest.mark.mobile
def test_disposable_email_refused(driver, base_url, stack, steps):
    page = SignUpPage(driver, base_url)

    page.sign_up("x@mailinator.com", PASSWORD)
    message = page.email_error()
    steps.shot("disposable address refused")
    login = stack.client().post("/api/v1/auth/login", json={"email": "x@mailinator.com", "password": PASSWORD})

    assert "permanent email" in message.lower()
    assert login.status_code == 401  # no account was created


@pytest.mark.tc("E2E-AUTH-006")
@pytest.mark.mobile
def test_password_reset(driver, base_url, stack, steps):
    account = stack.sign_up()
    page = PasswordResetPage(driver, base_url)
    new_password = "green-Field-77"

    page.open_from_sign_in()
    steps.shot("forgot password page")
    sent = page.ask_for_link(account.email)
    steps.shot("link sent")
    done = page.set_new_password(stack.latest_link(account.email, "reset"), new_password)
    steps.shot("new password saved")
    old_login = stack.client().post("/api/v1/auth/login", json={"email": account.email, "password": PASSWORD})
    signin = SignUpPage(driver, base_url)
    signin.sign_in(account.email, new_password)
    signin.wait_until_done()
    steps.shot("signed in with the new password")

    assert "emailed a link" in sent
    assert "saved" in done
    assert old_login.status_code == 401
