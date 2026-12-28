"""axe-core on every page, in English and light and then in Bangla and dark: no serious or critical finding (SEC-A11Y-001).

The other journeys are scanned too (support/axe.py); this one makes sure that no page and no look is left out.
"""

import pytest
from conftest import ADMIN_EMAIL, ADMIN_SECRET
from pages import AdminLoginPage
from pages.base import Page, tid
from support.axe import AxeScanner
from support.stack import PASSWORD

LOOKS = [("en", "light"), ("bn", "dark")]
SIGNED_OUT = ["", "signin", "signup", "forgot", "reset?token=none", "terms", "privacy", "admin-login", "no-such-page"]
ADMIN = ["", "/users", "/activity", "/analytics", "/notifications", "/reports"]

# The page has something to read, no placeholder is left, and nothing moves: a half-faded text would fail on its contrast.
SETTLED = """
return document.readyState === 'complete' && !!document.querySelector('h1')
  && !document.querySelector('[class*="animate-pulse"]')
  && document.getAnimations().every(a => a.playState === 'finished');
"""


@pytest.fixture
def scan(driver, base_url, axe_source, steps):
    """Scans a list of pages in both looks; fails with "page (look): rule: elements" for each finding."""
    driver.execute_cdp_cmd(
        "Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}
    )
    scanner = AxeScanner(axe_source)
    page = Page(driver, base_url)

    def look_at(path: str, look: str) -> list[str]:
        found = AxeScanner.blocking(scanner.scan(driver, path))
        return [f"/next/{path} ({look}): {v['id']}: {v['targets']}" for v in found]

    def run(paths: list[str], opened: dict[str, str] | None = None) -> None:
        problems = []
        for language, theme in LOOKS:
            driver.get(f"{base_url}/next/terms")  # any page of the site, to reach its storage
            driver.execute_script(
                "localStorage.setItem('adbanao-lang', arguments[0]); localStorage.setItem('adbanao-theme', arguments[1]);"
                "localStorage.setItem('adbanao-guide-hidden', '1');",
                language,
                theme,
            )
            for path in paths:
                driver.get(f"{base_url}/next/{path}")
                page.wait().until(lambda d: d.execute_script(SETTLED))
                assert driver.execute_script("return document.documentElement.lang") == language, path
                problems += look_at(path, f"{language}, {theme}")
                button = (opened or {}).get(path)
                if button:  # what a button opens is part of the page
                    page.click(button)
                    problems += look_at(path, f"{language}, {theme}, {button}")
        assert not problems, "\n" + "\n".join(problems)

    return run


@pytest.mark.mobile
@pytest.mark.tc("SEC-A11Y-001")
def test_the_public_pages_have_no_serious_finding(scan):
    scan(SIGNED_OUT)


@pytest.mark.mobile
@pytest.mark.tc("SEC-A11Y-001")
def test_the_pages_of_a_seller_have_no_serious_finding(scan, seller, driver, base_url):
    account, product = seller
    made = account.post(f"/products/{product['id']}/ads", json={"size": "fb", "template": "cream", "language": "en"})
    assert made.status_code in (200, 201), made.text
    ad = made.json()["id"]
    paths = ["dashboard", "brands", "products", f"ads/{ad}", "create", f"create?ad={ad}", "profile"]
    opened = {"dashboard": "bell", "create": "report-open", f"create?ad={ad}": "avatar", "profile": "delete-open"}
    scan(paths, opened)


@pytest.mark.tc("SEC-A11Y-001")
def test_the_admin_pages_have_no_serious_finding(scan, stack, driver, base_url):
    account = stack.ensure_account(ADMIN_EMAIL, "E2E Admin")
    AdminLoginPage(driver, base_url).sign_in(ADMIN_EMAIL, PASSWORD, ADMIN_SECRET)
    Page(driver, base_url).wait().until(lambda d: d.find_elements(*tid("lang-toggle")))
    me = account.get("/users/me").json()["id"]
    scan([f"admin{page}" for page in [*ADMIN, f"/users/{me}"]])
