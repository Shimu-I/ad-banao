"""The page of one saved ad (/ads/<id>): checks, Approve, Download, Share, post text and history."""

from __future__ import annotations

from .base import Page, tid

PICTURES_DRAWN = """
const pictures = [...document.querySelectorAll('[data-testid="ad-picture"], [data-testid="version"] img')];
return pictures.length > 1 && pictures.every(p => p.complete && p.naturalWidth > 0);
"""


class AdPage(Page):
    """One saved ad."""

    def open(self, ad_id: int) -> AdPage:
        """Go to the ad and wait until it was checked."""
        self.driver.get(f"{self.base_url}/ads/{ad_id}")
        return self.wait_checked()

    def wait_checked(self) -> AdPage:
        """Wait until the check that runs when the page opens has ended."""
        self.visible("check-result")
        self.wait().until(lambda d: d.find_element(*tid("check-again")).get_attribute("aria-busy") is None)
        return self

    def read_back(self) -> None:
        """Have the browser read the words in the picture; the reader and its language files are loaded for it."""
        self.click("read-back")
        self.wait(120).until(lambda d: "ocr" in self.checks())

    def status(self) -> str:
        """The status under the picture's title: draft, needs_fix, verified or approved."""
        return str(self.present("ad-status").get_attribute("data-status"))

    def wait_status(self, status: str) -> None:
        """Wait until the ad has this status."""
        self.wait().until(lambda d: self.status() == status)

    def checks(self) -> dict[str, str]:
        """The result of each check, by its name."""
        rows = self.present("checks").find_elements("css selector", "li[data-check]")
        return {str(row.get_attribute("data-check")): str(row.get_attribute("data-result")) for row in rows}

    def levels(self) -> dict[str, str]:
        """How much the result of each rule matters, by the code of the rule: stop, advice or passed."""
        rows = self.present("checks").find_elements("css selector", "li[data-rule]")
        return {str(row.get_attribute("data-rule")): str(row.get_attribute("data-level")) for row in rows}

    def fix(self, rule: str) -> None:
        """Press Fix on the result of one rule and wait until it passes."""
        row = self.present("checks").find_element("css selector", f'li[data-rule="{rule}"]')
        self.into_view(row.find_element(*tid("fix"))).click()
        self.wait(60).until(lambda d: self.levels().get(rule) == "passed")

    def is_enabled(self, name: str) -> bool:
        """Whether a button can be pressed."""
        return bool(self.present(name).is_enabled())

    def approve(self) -> None:
        """Approve the ad and wait until it may leave the app."""
        self.click("approve")
        self.wait_status("approved")
        self.wait().until(lambda d: self.is_enabled("download") and self.is_enabled("share"))

    def versions(self) -> list[int]:
        """The numbers of the listed versions, newest first."""
        return [int(str(row.get_attribute("data-version"))) for row in self.all("version")]

    def wait_versions(self, *numbers: int) -> None:
        """Wait until exactly these versions are listed."""
        self.wait().until(lambda d: self.versions() == list(numbers))

    def go_back_to(self, number: int) -> None:
        """Press "Use this version" on one version."""
        row = next(row for row in self.all("version") if row.get_attribute("data-version") == str(number))
        self.into_view(row.find_element(*tid("version-use"))).click()

    def wait_pictures(self) -> None:
        """Wait until the ad and its versions are drawn; the versions load when they come into view."""
        for row in self.all("version"):
            self.into_view(row)
        self.wait().until(lambda d: d.execute_script(PICTURES_DRAWN))

    def edit(self) -> None:
        """Open the ad in the editor."""
        self.click("edit-ad")
        self.wait().until(lambda d: "/create?ad=" in d.current_url)
