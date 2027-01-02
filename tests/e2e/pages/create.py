"""The create page at /create: product form, the ad and its editor, its checks, Approve and Download."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlparse

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as ec

from .base import Page, tid

# Whether an element stands where it stood 100 ms ago: the page scrolls smoothly, also after typing on the ad.
STANDS_STILL = """
const [element, done] = arguments, before = element.getBoundingClientRect();
setTimeout(() => {
  const now = element.getBoundingClientRect();
  done(now.x === before.x && now.y === before.y);
}, 100);
"""


class CreatePage(Page):
    """The ad maker."""

    def open(self, ad_id: int | None = None) -> CreatePage:
        """Go to the page, empty or with a saved ad."""
        self.driver.get(f"{self.base_url}/create" + (f"?ad={ad_id}" if ad_id else ""))
        self.visible("create-ad")
        self.dismiss_guide()
        if ad_id:
            self.wait(60).until(lambda d: d.find_element(*tid("piece-headline")).is_displayed())
        return self

    def dismiss_guide(self) -> None:
        """The "How to start" guide opens on a first visit, once the page knows who is signed in; Skip closes it."""
        try:
            self.click_when_ready("guide-skip", timeout=8)
        except TimeoutException:
            return  # not shown: the user said "don't show this again" before
        self.wait().until(ec.invisibility_of_element_located(tid("guide-skip")))

    def fill_product(self, brand: str, name: str, price: str, photo: Path) -> None:
        """Fill the product form."""
        self.present("photo-input").send_keys(str(photo))  # the hidden file input accepts a path directly
        self.click("more-options")  # the brand sits under "More options"
        self.type("brand-name", brand)
        self.type("product-name", name)
        self.type("product-price", price)

    def choose_photo(self, photo: Path) -> None:
        """Take another photo for the form."""
        self.present("photo-input").send_keys(str(photo))

    def photo_note(self) -> str:
        """Wait for the remark under the photo and give its words."""
        return self.wait(30).until(lambda d: d.find_element(*tid("photo-note")).text.strip())

    def typed(self, field: str) -> str:
        """What stands in a box of the product form."""
        return self.present(field).get_attribute("value") or ""

    def remove_background(self) -> None:
        """Press "Remove background" and wait for the preview; the model and its runtime are loaded the first time."""
        self.click("remove-background")
        self.wait(90).until(lambda d: d.find_element(*tid("keep-cutout")).is_displayed())

    def keep_cutout(self) -> None:
        """Keep the picture without its background."""
        self.click("keep-cutout")
        self.wait(30).until(lambda d: d.find_element(*tid("undo-cutout")).is_displayed())

    def choose_language(self, language: str) -> None:
        """Pick the language of the ad: "en" or "bn" (under "More options")."""
        button = (By.CSS_SELECTOR, f'[data-lang="{language}"]')
        self.into_view(self.driver.find_element(*button)).click()
        self.wait().until(lambda d: d.find_element(*button).get_attribute("aria-pressed") == "true")

    def create_ad(self) -> None:
        """Press Create and wait for the saved picture."""
        self.click("create-ad")
        self.wait(60).until(lambda d: d.find_element(*tid("saved-picture")).is_displayed())

    def ad_id(self) -> int:
        """The id of the ad the page shows (from ?ad=)."""
        self.wait().until(lambda d: "ad=" in d.current_url)
        return int(parse_qs(urlparse(self.driver.current_url).query)["ad"][0])

    def ai_note(self) -> str:
        """The note that says who wrote the words."""
        return self.text_of("ai-note")

    # ---- checks, approval, download

    def checks(self) -> list[tuple[str, str]]:
        """(module, result) for each check the server reported, once the list is shown."""
        self.into_view(self.visible("checks"))  # in the screenshot
        return [
            (li.get_attribute("data-check"), li.get_attribute("data-result"))
            for li in self.driver.find_elements(By.CSS_SELECTOR, '[data-testid="checks"] li')
        ]

    def check_text(self, module: str) -> str:
        """What the list says about one check."""
        item = self.driver.find_element(By.CSS_SELECTOR, f'[data-testid="checks"] li[data-check="{module}"]')
        return str(item.text)

    def wait_check_result(self, result: str, timeout: float = 30) -> None:
        """Wait for the overall result of the checks."""
        self.wait(timeout).until(lambda d: d.find_element(*tid("check-result")).get_attribute("data-result") == result)

    def is_enabled(self, name: str) -> bool:
        """Whether a button can be pressed."""
        return bool(self.present(name).is_enabled())

    def wait_enabled(self, name: str, enabled: bool = True) -> None:
        """Wait until a button can (or cannot) be pressed."""
        self.wait().until(lambda d: d.find_element(*tid(name)).is_enabled() == enabled)

    def approve(self) -> None:
        """Approve the ad."""
        self.wait_enabled("approve")
        self.click("approve")
        self.wait().until(lambda d: d.find_element(*tid("approve")).text == "Approved")

    def download(self) -> None:
        """Download the approved picture."""
        self.wait_enabled("download")
        self.click("download")

    def edit_tagline(self, text: str) -> None:
        """Change the tagline in the text fields."""
        self.type("field-tagline", text)

    def wait_toast(self, words: str) -> str:
        """The latest message; read from textContent because the toast fades in and out."""
        return self.wait_content("toast", words)

    def hint(self) -> str:
        """The line under Approve."""
        return self.text_of("approval-hint")

    def post_text(self) -> str:
        """The post text for the chosen platform (the box under the ad)."""
        return str(self.present("post-text").get_attribute("value") or "")

    # ---- the editor on the ad

    def piece_text(self, piece: str) -> str:
        """The words of one piece of the ad (headline, tagline, price, button)."""
        return str(self.present(f"piece-{piece}").text).strip()

    def piece_position(self, piece: str) -> tuple[float, float]:
        """Where a piece sits, as percentages of the ad (its style left/top)."""
        style = self.driver.execute_script(
            "const s = arguments[0].style; return [parseFloat(s.left), parseFloat(s.top)];",
            self.present(f"piece-{piece}"),
        )
        return float(style[0]), float(style[1])

    def type_on_ad(self, piece: str, text: str) -> None:
        """Double-click a piece of the ad, type over its words and press Enter."""
        element = self.into_view(self.visible(f"piece-{piece}"))
        ActionChains(self.driver).double_click(element).perform()
        self.wait().until(
            lambda d: (
                d.find_element(By.CSS_SELECTOR, f'[data-ed="{piece}"]').get_attribute("contenteditable")
                in ("true", "plaintext-only")
            )
        )
        ActionChains(self.driver).key_down(Keys.CONTROL).send_keys("a").key_up(Keys.CONTROL).send_keys(text).send_keys(
            Keys.ENTER
        ).perform()
        self.wait().until(lambda d: self.piece_text(piece) == text)

    def drag(self, piece: str, dx: int, dy: int) -> None:
        """Drag a piece by a number of screen pixels."""
        element = self.into_view(self.visible(f"piece-{piece}"))
        self.wait().until(lambda d: d.execute_async_script(STANDS_STILL, element))
        ActionChains(self.driver).click_and_hold(element).move_by_offset(dx // 2, dy // 2).move_by_offset(
            dx - dx // 2, dy - dy // 2
        ).release().perform()

    def has_piece(self, piece: str) -> bool:
        """Whether a piece is on the ad."""
        return bool(self.driver.find_elements(*tid(f"piece-{piece}")))

    def switch_piece(self, piece: str) -> None:
        """Hide a piece, or show it again, with its button in the list of pieces."""
        before = self.has_piece(piece)
        self.into_view(self.driver.find_element(By.CSS_SELECTOR, f'[data-vis="{piece}"]')).click()
        self.wait().until(lambda _: self.has_piece(piece) != before)

    def choose_template(self, index: int) -> None:
        """Pick a colour template."""
        self.click(f"template-{index}")
        self.wait().until(lambda d: d.find_element(*tid(f"template-{index}")).get_attribute("aria-pressed") == "true")

    def chosen_template(self) -> int:
        """The index of the pressed template button."""
        for button in self.driver.find_elements(By.CSS_SELECTOR, '[data-testid^="template-"]'):
            if button.get_attribute("aria-pressed") == "true":
                return int(str(button.get_attribute("data-testid")).rsplit("-", 1)[1])
        raise AssertionError("no template is pressed")

    def undo(self) -> None:
        """One step back."""
        self.click("undo")

    def redo(self) -> None:
        """One step forward again."""
        self.click("redo")

    def wait_saved(self) -> None:
        """Wait for the saved indicator after an edit."""
        self.wait(60).until(lambda d: "Saved" in (d.find_element(*tid("save-state")).text or ""))
