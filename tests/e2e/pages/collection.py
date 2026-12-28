"""The brands and products pages (/next/brands, /next/products): cards, the form at the side, archive and restore."""

from __future__ import annotations

from pathlib import Path

from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class CollectionPage(Page):
    """A page that lists brands or products."""

    def open(self, kind: str) -> CollectionPage:
        """Go to "brands" or "products"."""
        self.driver.get(f"{self.base_url}/next/{kind}")
        self.visible("record-add")
        return self

    def names(self) -> list[str]:
        """The names on the cards, in order."""
        return [str(name.text) for name in self.all("record-name")]

    def wait_names(self, *names: str) -> None:
        """Wait until exactly these records are listed."""
        self.wait().until(lambda d: self.names() == list(names))

    def _press(self, action: str, name: str) -> None:
        """Press a button on the card with this name."""

        def button(_: object) -> WebElement | bool:
            for card in self.all("record-card"):
                if card.find_element(*tid("record-name")).text == name:
                    return card.find_element(*tid(f"record-{action}"))
            return False

        self.into_view(self.wait().until(button)).click()

    def start_new(self) -> None:
        """Open an empty form."""
        self.click("record-add")
        self.visible("form-save")

    def start_edit(self, name: str) -> None:
        """Open the form of a record."""
        self._press("edit", name)
        self.visible("form-save")

    def choose_picture(self, picture: Path) -> None:
        """Choose the logo or photo."""
        self.present("field-picture").send_keys(str(picture))

    def save(self) -> None:
        """Send the form and wait until it is gone."""
        self.click("form-save")
        self.wait().until(ec.invisibility_of_element_located(tid("form-save")))

    def archive(self, name: str) -> None:
        """Archive a record."""
        self._press("archive", name)

    def restore(self, name: str) -> None:
        """Restore an archived record."""
        self._press("restore", name)

    def toggle_archived(self) -> None:
        """Tick or untick "Show archived"."""
        self.click("show-archived")
