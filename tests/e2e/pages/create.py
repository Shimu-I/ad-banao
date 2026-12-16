"""The create page at /next/create: product form, the ad, its checks, Approve and Download."""

from pathlib import Path
from urllib.parse import parse_qs, urlparse

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid


class CreatePage(Page):
    def open(self) -> "CreatePage":
        self.driver.get(f"{self.base_url}/next/create")
        self.visible("create-ad")
        self.dismiss_guide()
        return self

    def dismiss_guide(self) -> None:
        """The "How to start" guide opens on a first visit, once the page knows who is signed in; Skip closes it."""
        try:
            self.click_when_ready("guide-skip", timeout=8)
        except TimeoutException:
            return  # not shown: the user said "don't show this again" before
        self.wait().until(ec.invisibility_of_element_located(tid("guide-skip")))

    def fill_product(self, brand: str, name: str, price: str, photo: Path) -> None:
        self.present("photo-input").send_keys(str(photo))  # the hidden file input accepts a path directly
        self.click("more-options")  # the brand sits under "More options"
        self.type("brand-name", brand)
        self.type("product-name", name)
        self.type("product-price", price)

    def create_ad(self) -> None:
        self.click("create-ad")
        self.wait(60).until(lambda d: d.find_element(*tid("saved-picture")).is_displayed())

    def ad_id(self) -> int:
        self.wait().until(lambda d: "ad=" in d.current_url)
        return int(parse_qs(urlparse(self.driver.current_url).query)["ad"][0])

    def ai_note(self) -> str:
        return self.text_of("ai-note")

    def checks(self) -> list[tuple[str, str]]:
        """(module, result) for each check the server reported, once the list is shown."""
        listing = self.visible("checks")
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", listing)  # in the screenshot
        return [
            (li.get_attribute("data-check"), li.get_attribute("data-result"))
            for li in self.driver.find_elements(By.CSS_SELECTOR, '[data-testid="checks"] li')
        ]

    def wait_check_result(self, result: str) -> None:
        self.wait().until(lambda d: d.find_element(*tid("check-result")).get_attribute("data-result") == result)

    def is_enabled(self, name: str) -> bool:
        return self.present(name).is_enabled()

    def wait_enabled(self, name: str, enabled: bool = True) -> None:
        self.wait().until(lambda d: d.find_element(*tid(name)).is_enabled() == enabled)

    def approve(self) -> None:
        self.wait_enabled("approve")
        self.click("approve")
        self.wait().until(lambda d: d.find_element(*tid("approve")).text == "Approved")

    def download(self) -> None:
        self.wait_enabled("download")
        self.click("download")

    def edit_tagline(self, text: str) -> None:
        self.type("field-tagline", text)

    def wait_toast(self, words: str) -> str:
        """The latest message; read from textContent because the toast fades in and out."""
        self.wait().until(lambda d: words in (d.find_element(*tid("toast")).get_attribute("textContent") or ""))
        return self.present("toast").get_attribute("textContent") or ""

    def hint(self) -> str:
        return self.text_of("approval-hint")
