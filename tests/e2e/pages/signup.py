"""Sign in and sign up (/next/signin, /next/signup)."""

from __future__ import annotations

from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class SignUpPage(Page):
    """The sign-in and sign-up forms."""

    def sign_up(self, email: str, password: str) -> None:
        """Fill and send the sign-up form."""
        self.driver.get(f"{self.base_url}/next/signup")
        self.type("signup-email", email)
        self.type("signup-password", password)
        self.click("signup-terms")
        self.click("signup-submit")

    def confirm_code(self, code: str) -> None:
        """Type the emailed code on the sign-up page's code step, and send it."""
        self.visible("signup-code")
        self.type("signup-code", code)
        self.click("signup-code-submit")

    def code_error(self) -> str:
        """The message under the code box after a wrong code."""
        self.wait().until(lambda d: d.find_element(*tid("signup-code-error")).text.strip())
        return self.text_of("signup-code-error")

    def sign_in(self, email: str, password: str) -> None:
        """Fill and send the sign-in form."""
        self.driver.get(f"{self.base_url}/next/signin")
        self.submit_sign_in(email, password)

    def submit_sign_in(self, email: str, password: str) -> None:
        """Fill and send the sign-in form that is open already."""
        self.type("signin-email", email)
        self.type("signin-password", password)
        self.click("signin-submit")

    def sign_in_error(self) -> str:
        """The message the sign-in form shows after the server refused."""
        self.wait().until(lambda d: d.find_element(*tid("signin-error")).text.strip())
        return self.text_of("signin-error")

    def email_error(self) -> str:
        """The message under the sign-up email field."""
        self.wait().until(lambda d: d.find_element(*tid("signup-email-error")).text.strip())
        return self.text_of("signup-email-error")

    def field_states(self) -> dict[str, str | None]:
        """aria-invalid of the email and password fields, so a test can see that neither is singled out."""
        return {name: self.present(name).get_attribute("aria-invalid") for name in ("signin-email", "signin-password")}

    def wait_until_done(self) -> None:
        """Signed in and on the dashboard: the header's avatar shows a letter instead of "?"."""
        self.wait().until(ec.url_contains("/next/dashboard"))
        self.wait().until(lambda d: d.find_element(*tid("avatar")).text.strip() not in ("", "?"))
