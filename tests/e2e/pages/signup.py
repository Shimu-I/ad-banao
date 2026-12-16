"""Sign in and sign up: the forms live in an iframe (#authFrame) over the home page."""

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class SignUpPage(Page):
    def _enter_frame(self, fragment: str) -> None:
        self.driver.get(f"{self.base_url}/next/{fragment}")
        self.wait().until(ec.frame_to_be_available_and_switch_to_it((By.ID, "authFrame")))

    def sign_up(self, email: str, password: str) -> None:
        self._enter_frame("#signup")
        self.type("signup-email", email)
        self.type("signup-password", password)
        self.click("signup-terms")
        self.click("signup-submit")

    def sign_in(self, email: str, password: str) -> None:
        self._enter_frame("#signin")
        self.type("signin-email", email)
        self.type("signin-password", password)
        self.click("signin-submit")

    def wait_until_done(self) -> None:
        """Back on the page around the frame, signed in: the header's avatar shows a letter instead of "?".
        The home page closes the frame itself once the server answered, so its own "done" panel may never show."""
        self.driver.switch_to.default_content()
        self.wait().until(lambda d: d.find_element(*tid("avatar")).text.strip() not in ("", "?"))
