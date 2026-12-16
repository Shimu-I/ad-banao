"""Shared helpers: find by data-testid and wait explicitly (never sleep)."""

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.ui import WebDriverWait

WAIT = 30  # seconds; the first render of an ad on a cold server is the slowest step


def tid(name: str) -> tuple[str, str]:
    return By.CSS_SELECTOR, f'[data-testid="{name}"]'


class Page:
    def __init__(self, driver, base_url: str):
        self.driver, self.base_url = driver, base_url

    def wait(self, timeout: float = WAIT) -> WebDriverWait:
        return WebDriverWait(self.driver, timeout)

    def visible(self, name: str, timeout: float = WAIT) -> WebElement:
        return self.wait(timeout).until(ec.visibility_of_element_located(tid(name)))

    def present(self, name: str, timeout: float = WAIT) -> WebElement:
        return self.wait(timeout).until(ec.presence_of_element_located(tid(name)))

    def click(self, name: str) -> None:
        self.click_when_ready(name, WAIT)

    def click_when_ready(self, name: str, timeout: float) -> None:
        element = self.wait(timeout).until(ec.element_to_be_clickable(tid(name)))
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", element)  # the page scrolls smoothly; a click mid-animation misses
        element.click()

    def type(self, name: str, text: str) -> None:
        field = self.visible(name)
        field.clear()
        field.send_keys(text)

    def text_of(self, name: str) -> str:
        return self.present(name).text
