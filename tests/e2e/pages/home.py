"""The home page at /next/: header with the account menu once signed in."""

from __future__ import annotations

from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class HomePage(Page):
    """The home page."""

    def open(self, fragment: str = "") -> HomePage:
        """Go to the home page (optionally at one of its sections, such as #faq)."""
        self.driver.get(f"{self.base_url}/next/{fragment}")
        return self

    def account_name(self) -> str:
        """The name in the account menu (the menu is opened to read it)."""
        self.click("avatar")
        self.wait().until(lambda d: d.find_element(*tid("account-name")).text.strip())
        return self.text_of("account-name")

    def go_to_dashboard(self) -> None:
        """Follow the dashboard link: in the header, or in the account menu on a narrow screen.

        Signing in opens the dashboard by itself; then there is nothing to follow.
        """
        if "/next/dashboard" in self.driver.current_url:
            return
        if self.shown("dashboard-link"):
            self.click("dashboard-link")
        else:
            self.click("avatar")
            self.click("menu-dashboard")
        self.wait().until(ec.url_contains("/next/dashboard"))
