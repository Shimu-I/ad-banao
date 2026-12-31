"""Making ads from a brief: the brief's form and the page with the three suggestions (/briefs/<id>)."""

from __future__ import annotations

from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import Select

from .base import Page, tid

PICTURES_DRAWN = """
const pictures = [...document.querySelectorAll('[data-testid="variant"] img')];
return pictures.length === 3 && pictures.every(p => p.complete && p.naturalWidth > 0);
"""


class VariantsPage(Page):
    """The three ads suggested for a brief."""

    def choose(self, field: str, option: str) -> None:
        """Pick an option of the brief's form by its words."""
        Select(self.into_view(self.visible(f"field-{field}"))).select_by_visible_text(option)

    def make(self) -> None:
        """Ask for three ads and wait until all of them are drawn."""
        self.click("make-variants")
        self.wait(90).until(lambda d: d.execute_script(PICTURES_DRAWN))

    def cards(self) -> list[WebElement]:
        """The suggestions, in order."""
        return self.all("variant")

    def reasons(self) -> list[list[str]]:
        """The reasons on each card."""
        return [[str(one.text) for one in card.find_elements(*tid("variant-reason"))] for card in self.cards()]

    def headline(self, number: int) -> str:
        """The headline of one suggestion, counted from 1."""
        return str(self.cards()[number - 1].find_element(*tid("variant-headline")).text)

    def pick(self, number: int) -> int:
        """Use one suggestion, counted from 1; returns the id of the ad whose page opens."""
        self.into_view(self.cards()[number - 1].find_element(*tid("variant-pick"))).click()
        self.wait().until(lambda d: "/ads/" in d.current_url)
        return int(self.driver.current_url.rstrip("/").rsplit("/", 1)[1])
