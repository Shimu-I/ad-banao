"""The home page at /next/: header with the account menu once signed in."""

from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class HomePage(Page):
    def open(self, fragment: str = "") -> "HomePage":
        self.driver.get(f"{self.base_url}/next/{fragment}")
        return self

    def account_name(self) -> str:
        """The name in the account menu (the menu is opened to read it)."""
        self.click("avatar")
        self.wait().until(lambda d: d.find_element(*tid("account-name")).text.strip())
        return self.text_of("account-name")

    def go_to_dashboard(self) -> None:
        self.click("dashboard-link")
        self.wait().until(ec.url_contains("/next/dashboard"))
