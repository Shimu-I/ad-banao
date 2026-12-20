"""The admin sign-in page (/next/admin-login) and the admin console (/next/admin)."""

from __future__ import annotations

from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class AdminLoginPage(Page):
    """Sign-in with the secret word."""

    def sign_in(self, email: str, password: str, secret_word: str) -> None:
        """Fill and send the admin sign-in form, then wait for the console."""
        self.driver.get(f"{self.base_url}/next/admin-login")
        self.type("admin-email", email)
        self.type("admin-password", password)
        self.type("admin-secret", secret_word)
        self.click("admin-signin")
        self.wait().until(ec.url_matches(r"/next/admin/?($|[?#])"))


class AdminPage(Page):
    """The admin console."""

    def go_users(self) -> None:
        """Open the Users page from the left menu (the console shows one page at a time)."""
        self.driver.execute_script("location.hash = 'users'")
        self.visible("user-search")

    def search(self, text: str) -> None:
        """Search the user list and wait until only matching rows show."""
        self.go_users()
        self.type("user-search", text)
        self.wait().until(lambda d: self._only_matches(text))

    def _only_matches(self, text: str) -> bool:
        # The list re-renders while the search runs; a row replaced mid-read means "not yet", not a failure (REG-021).
        try:
            rows = self.rows()
            return bool(rows) and all(text in (row.get_attribute("data-email") or "") for row in rows)
        except StaleElementReferenceException:
            return False

    def rows(self) -> list:
        """The user rows the layout shows (table on desktop, cards on a phone)."""
        return self.shown("user-row")

    def open_user(self, email: str) -> None:
        """Open a user's own page (#user/<id>) from the list."""
        row = next(row for row in self.rows() if row.get_attribute("data-email") == email)
        self.into_view(row).click()
        self.visible("user-suspend")

    def suspend_open_user(self) -> None:
        """Suspend the user whose panel is open, confirming in the dialog."""
        self.click("user-suspend")
        self.click("confirm-yes")
        self.wait_content("toast", "suspended")

    def status_of(self, email: str) -> str | None:
        """data-active of the user's status badge in the list ("true" or "false")."""
        if self.shown("panel-close"):  # on the user's page: go back to the list first
            self.close_panel()
        row = next(row for row in self.rows() if row.get_attribute("data-email") == email)
        return row.find_element(By.CSS_SELECTOR, '[data-testid="user-status"]').get_attribute("data-active")

    def close_panel(self) -> None:
        """Leave the user's page with its back link, back to the list."""
        self.click("panel-close")
        self.wait().until(lambda d: not self.shown("panel-close"))

    def export_users(self) -> None:
        """Download the user list as CSV."""
        if self.shown("panel-close"):
            self.close_panel()
        self.click("export-users")
        self.wait().until(lambda d: d.find_element(*tid("toast")).get_attribute("textContent"))
