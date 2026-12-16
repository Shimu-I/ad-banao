"""The dashboard at /next/dashboard: the user's ads and the account menu."""

from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class DashboardPage(Page):
    def open(self) -> "DashboardPage":
        self.driver.get(f"{self.base_url}/next/dashboard")
        return self

    def wait_loaded(self) -> "DashboardPage":
        self.visible("dashboard")
        return self

    def account_name(self) -> str:
        self.click("avatar")
        self.wait().until(lambda d: d.find_element(*tid("account-name")).text.strip())
        return self.text_of("account-name")

    def sign_out(self) -> None:
        if not self.driver.find_element(*tid("sign-out")).is_displayed():
            self.click("avatar")
        self.click("sign-out")
        self.wait().until(lambda d: "/next/dashboard" not in d.current_url)

    def open_latest_ad(self) -> None:
        self.click("ad-card")
        self.wait().until(ec.url_contains("/next/create?ad="))
