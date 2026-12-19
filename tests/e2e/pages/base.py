"""Shared helpers: find by data-testid and wait explicitly (never sleep)."""

from __future__ import annotations

from typing import Any

from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.ui import WebDriverWait

WAIT = 30  # seconds; the first render of an ad on a cold server is the slowest step


def tid(name: str) -> tuple[str, str]:
    """A locator for one data-testid."""
    return By.CSS_SELECTOR, f'[data-testid="{name}"]'


class Page:
    """A page of the app, reached at base_url."""

    def __init__(self, driver: Any, base_url: str) -> None:
        """Keep the browser and the stack's address."""
        self.driver, self.base_url = driver, base_url

    def wait(self, timeout: float = WAIT) -> WebDriverWait:
        """An explicit wait on this browser.

        An element read while the page re-renders it (the editor after a double-click, the dashboard reloading after
        the email code) goes stale; that means "not yet", so the wait reads it again instead of failing.
        """
        return WebDriverWait(self.driver, timeout, ignored_exceptions=[StaleElementReferenceException])

    def visible(self, name: str, timeout: float = WAIT) -> WebElement:
        """The element once it is shown."""
        return self.wait(timeout).until(ec.visibility_of_element_located(tid(name)))

    def present(self, name: str, timeout: float = WAIT) -> WebElement:
        """The element once it is in the page, shown or not."""
        return self.wait(timeout).until(ec.presence_of_element_located(tid(name)))

    def all(self, name: str) -> list[WebElement]:
        """Every element with this data-testid right now."""
        return list(self.driver.find_elements(*tid(name)))

    def shown(self, name: str) -> list[WebElement]:
        """The displayed elements with this data-testid (the table or the cards, whichever the layout shows)."""
        return [element for element in self.all(name) if element.is_displayed()]

    def into_view(self, element: WebElement) -> WebElement:
        """Scroll the element to the middle at once; the page scrolls smoothly, and a click mid-animation misses."""
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", element)
        return element

    def click(self, name: str, timeout: float = WAIT) -> None:
        """Click the element once it can be clicked."""
        element = self.wait(timeout).until(ec.element_to_be_clickable(tid(name)))
        self.into_view(element).click()

    def click_when_ready(self, name: str, timeout: float) -> None:
        """Click with a custom wait."""
        self.click(name, timeout)

    def type(self, name: str, text: str) -> None:
        """Replace a field's text."""
        field = self.visible(name)
        field.clear()
        field.send_keys(text)

    def text_of(self, name: str) -> str:
        """The element's text."""
        return str(self.present(name).text)

    def content_of(self, name: str) -> str:
        """The element's textContent, also while it is hidden or fading."""
        return str(self.present(name).get_attribute("textContent") or "")

    def wait_content(self, name: str, words: str, timeout: float = WAIT) -> str:
        """Wait until the element's textContent holds the words; return it (toasts fade in and out)."""
        self.wait(timeout).until(lambda d: words in (d.find_element(*tid(name)).get_attribute("textContent") or ""))
        return self.content_of(name)

    def visible_text(self) -> str:
        """All the text a person can see on the page."""
        return str(self.driver.find_element(By.TAG_NAME, "body").text)
