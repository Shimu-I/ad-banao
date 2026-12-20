"""Sign in and sign up: the forms live in an iframe (#authFrame) over the home page."""

from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class SignUpPage(Page):
    """The sign-in and sign-up forms."""

    def _enter_frame(self, fragment: str) -> None:
        self.driver.get(f"{self.base_url}/next/{fragment}")
        self.wait().until(ec.frame_to_be_available_and_switch_to_it((By.ID, "authFrame")))

    def sign_up(self, email: str, password: str) -> None:
        """Fill and send the sign-up form."""
        self._enter_frame("#signup")
        self.type("signup-email", email)
        self.type("signup-password", password)
        self.click("signup-terms")
        self.click("signup-submit")

    def confirm_code(self, code: str) -> None:
        """Type the emailed code on the sign-up screen's code step (still inside the frame), and send it."""
        self.visible("signup-code")
        self.type("signup-code", code)
        self.click("signup-code-submit")

    def code_error(self) -> str:
        """The message under the code box after a wrong code (still inside the frame)."""
        self.wait().until(lambda d: d.find_element(*tid("signup-code-error")).text.strip())
        return self.text_of("signup-code-error")

    def sign_in(self, email: str, password: str) -> None:
        """Fill and send the sign-in form."""
        self._enter_frame("#signin")
        self.type("signin-email", email)
        self.type("signin-password", password)
        self.click("signin-submit")

    def sign_in_error(self) -> str:
        """The message the sign-in form shows after the server refused (still inside the frame)."""
        self.wait().until(lambda d: d.find_element(*tid("signin-error")).text.strip())
        return self.text_of("signin-error")

    def email_error(self) -> str:
        """The message under the sign-up email field (still inside the frame)."""
        self.wait().until(lambda d: d.find_element(*tid("signup-email-error")).text.strip())
        return self.text_of("signup-email-error")

    def field_states(self) -> dict[str, str | None]:
        """aria-invalid of the email and password fields, so a test can see that neither is singled out."""
        return {name: self.present(name).get_attribute("aria-invalid") for name in ("signin-email", "signin-password")}

    def wait_until_done(self) -> None:
        """Back on the page around the frame, signed in: the header's avatar shows a letter instead of "?".

        The home page closes the frame itself once the server answered, so its own "done" panel may never show.
        """
        self.driver.switch_to.default_content()
        self.wait().until(lambda d: d.find_element(*tid("avatar")).text.strip() not in ("", "?"))
