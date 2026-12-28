"""The dashboard at /next/dashboard: the gallery of saved ads, its filters, the account menu."""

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
        """Wait until the page is shown."""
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
        """Open the newest ad in the editor, through its own page."""
        self.click("ad-card")
        self.click("edit-ad")
        self.wait().until(ec.url_contains("/next/create?ad="))

    def wait_cards(self, count: int) -> None:
        """Wait until this many ads are listed."""
        self.wait().until(lambda d: len(self.shown("ad-card")) == count)

    def filter(self, status: str) -> None:
        """Show the ads in one status: all, draft, needs_fix, verified or approved."""
        self.click(f"filter-{status}")
        self.wait_filter(status)

    def wait_filter(self, status: str) -> None:
        """Wait until this status is the chosen one."""
        self.wait().until(lambda d: d.find_element(*tid(f"filter-{status}")).get_attribute("aria-current") == "true")
