"""The dashboard at /next/dashboard: the user's ads, products and brands, the account menu, the email-code box."""

from __future__ import annotations

from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class DashboardPage(Page):
    """The dashboard."""

    def open(self) -> DashboardPage:
        """Go to the dashboard."""
        self.driver.get(f"{self.base_url}/next/dashboard")
        return self

    def wait_loaded(self) -> DashboardPage:
        """Wait until the lists are shown."""
        self.visible("dashboard")
        return self

    def account_name(self) -> str:
        """The name in the account menu (the menu is opened to read it)."""
        self.click("avatar")
        self.wait().until(lambda d: d.find_element(*tid("account-name")).text.strip())
        return self.text_of("account-name")

    def sign_out(self) -> None:
        """Sign out from the account menu."""
        if not self.driver.find_element(*tid("sign-out")).is_displayed():
            self.click("avatar")
        self.click("sign-out")
        self.wait().until(lambda d: "/next/dashboard" not in d.current_url)

    def open_latest_ad(self) -> None:
        """Open the newest ad in the editor."""
        self.click("ad-card")
        self.wait().until(ec.url_contains("/next/create?ad="))

    def confirm_email(self, code: str) -> None:
        """Type the emailed code into the box that asks for it, and send it."""
        self.visible("email-gate")
        self.type("email-code", code)
        self.click("email-confirm")

    def show_tab(self, tab: str) -> None:
        """Show the ads, prods or brands list."""
        self.click(f"tab-{tab}")
        self.wait().until(lambda d: d.find_element(*tid(f"tab-{tab}")).get_attribute("aria-selected") == "true")
