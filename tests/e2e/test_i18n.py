"""Every page in English and Bangla shows no untranslated keys (E2E-I18N-001)."""

import re

import pytest
from conftest import ADMIN_EMAIL, ADMIN_SECRET
from pages import AdminLoginPage
from pages.base import Page
from support.stack import PASSWORD

# A visible text that is only a dotted key ("common.save", "tab.ads") is a translation the page did not find.
FIND_KEYS = r"""
const key = /^[a-z][a-zA-Z0-9]*(\.[a-zA-Z0-9]+)+$/;
const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
const found = [];
for (let node = walker.nextNode(); node; node = walker.nextNode()) {
  const text = node.textContent.trim();
  const box = node.parentElement;
  if (!text || !box || !box.checkVisibility || !box.checkVisibility()) continue;
  if (key.test(text) || text.includes('common.')) found.push(text);
}
return found;
"""
BANGLA = r"[ঀ-৿]"
ADMIN_PAGES = ["", "/users", "/activity", "/analytics", "/notifications", "/reports"]
PAGES_WITH_SWITCH = [
    *["/next/", "/next/dashboard", "/next/brands", "/next/products"],
    *[f"/next/admin{page}" for page in ADMIN_PAGES],
]
PAGES_WITHOUT_SWITCH = ["/next/create", "/next/profile"]  # no language switch of their own yet (P4-11)


def _untranslated(driver) -> list[str]:
    return list(driver.execute_script(FIND_KEYS))


def _bangla_letters(page: Page) -> int:
    return len(re.findall(BANGLA, page.visible_text()))


def _check_both_languages(page: Page, steps, name: str) -> None:
    page.visible("lang-toggle")
    english = _untranslated(page.driver)
    letters = _bangla_letters(page)  # the switch itself says "বাংলা", so count rather than look for any
    steps.shot(f"{name} English")
    page.click("lang-toggle")
    page.wait().until(lambda d: _bangla_letters(page) > letters + 20)
    bangla = _untranslated(page.driver)
    steps.shot(f"{name} Bangla")
    page.click("lang-toggle")  # back to English for the next page
    page.wait().until(lambda d: _bangla_letters(page) <= letters)
    assert english == [], f"{name} (en): {english}"
    assert bangla == [], f"{name} (bn): {bangla}"


@pytest.mark.tc("E2E-I18N-001")
def test_no_untranslated_keys_in_either_language(driver, base_url, stack, steps):
    stack.ensure_account(ADMIN_EMAIL, "E2E Admin")
    AdminLoginPage(driver, base_url).sign_in(ADMIN_EMAIL, PASSWORD, ADMIN_SECRET)  # an admin sees every page
    page = Page(driver, base_url)

    for path in PAGES_WITH_SWITCH:
        driver.get(f"{base_url}{path}")
        _check_both_languages(page, steps, path)
    for path in PAGES_WITHOUT_SWITCH:
        driver.get(f"{base_url}{path}")
        page.wait().until(lambda d: d.execute_script("return document.readyState") == "complete")
        found = _untranslated(driver)
        steps.shot(f"{path} English")
        assert found == [], f"{path}: {found}"
    driver.get(f"{base_url}/next/admin-login")
    _check_both_languages(page, steps, "/next/admin-login")
