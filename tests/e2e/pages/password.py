"""Forgot password and set a new password (/next/forgot, /next/reset?token=...)."""

from __future__ import annotations

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class PasswordResetPage(Page):
    """The two React pages of the reset flow."""

    def open_from_sign_in(self) -> None:
        """Open the sign-in form and follow its "Forgot password?" link (it leaves the sign-in frame)."""
        self.driver.get(f"{self.base_url}/next/#signin")
        self.wait().until(ec.frame_to_be_available_and_switch_to_it((By.ID, "authFrame")))
        self.click("signin-forgot")
        self.driver.switch_to.default_content()
        self.wait().until(ec.url_contains("/next/forgot"))

    def ask_for_link(self, email: str) -> str:
        """Send the forgot form and return the confirmation it shows."""
        self.type("forgot-email", email)
        self.click("forgot-submit")
        return self.visible("forgot-sent").text

    def set_new_password(self, path: str, password: str) -> str:
        """Open the emailed link and save a new password; returns the done message."""
        self.driver.get(f"{self.base_url}{path}")
        self.type("reset-password", password)
        self.click("reset-submit")
        self.wait().until(lambda d: d.find_elements(*tid("reset-done")) or d.find_element(*tid("reset-error")).text)
        return self.text_of("reset-done") if self.all("reset-done") else self.text_of("reset-error")
