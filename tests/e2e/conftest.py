"""Selenium 4 end-to-end tests (docs/testing/e2e-selenium.md).

Run against a stack that is already up: the API serving the built web app at /, with APP_ENV=test, a mail sink
and fake AI (compose.test.yml's `api-mail` service on :8001, or the throw-away one `make verify-e2e` starts):

    pytest tests/e2e                                              # headless desktop Chrome, http://localhost:8001
    pytest tests/e2e --device mobile                              # 390x844 with touch, only tests marked mobile
    pytest tests/e2e --headed --slowmo 300                        # visible browser, slowed down for a demo
    pytest tests/e2e --alluredir reports/allure-results           # Allure results with screenshots and axe reports

Selenium Manager downloads the matching chromedriver. After every step a screenshot is saved to
reports/e2e/<case id>[-mobile]/<nn>-<step>.png, and axe-core scans each new page (reports/e2e/axe-summary.json).
The live smoke case (E2E-SMOKE-001) needs SMOKE_EMAIL and SMOKE_PASSWORD in the environment; they are never written to
a file.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest

pytest.importorskip("selenium")

import allure
from selenium import webdriver
from support.axe import AxeScanner, find_axe, write_summary
from support.policy import refused_by_policy
from support.stack import SESSION_COOKIE, Account, Stack, new_email

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports" / "e2e"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
DEFAULT_URL = "http://localhost:8001"
DEVICES = {
    "desktop": {"window": "1366,900"},
    "mobile": {
        "window": "390,844",
        "emulation": {"deviceMetrics": {"width": 390, "height": 844, "pixelRatio": 3.0, "touch": True}},
    },
}
ADMIN_EMAIL = os.environ.get("E2E_ADMIN_EMAIL", "e2e-admin@adbanao.test")
ADMIN_SECRET = os.environ.get("E2E_ADMIN_SECRET", "e2e-secret-word")  # test-only word of the e2e stack, not a secret
_AXE_SCANS: list[dict[str, Any]] = []


def pytest_addoption(parser: pytest.Parser) -> None:
    """Options of the Selenium suite."""
    group = parser.getgroup("e2e")
    # backend/tests/api has --base-url too; when both suites are collected, whichever registers first wins
    with contextlib.suppress(ValueError):
        group.addoption("--base-url", default=None, help=f"where the stack runs (default {DEFAULT_URL})")
    group.addoption("--device", choices=sorted(DEVICES), default="desktop", help="browser profile")
    group.addoption("--headed", action="store_true", help="show the browser")
    group.addoption("--slowmo", type=int, default=0, help="pause in ms after each step, for demos")
    group.addoption("--axe-js", default=None, help="path to axe.min.js (default: web/node_modules/axe-core)")
    group.addoption("--a11y-gate", action="store_true", help="fail on serious/critical axe findings (SEC-A11Y-001)")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """The mobile run covers only the journeys marked mobile."""
    if config.getoption("--device") != "mobile":
        return
    skip = pytest.mark.skip(reason="desktop only: the mobile run covers the journeys marked mobile")
    for item in items:
        if "tests/e2e" in item.nodeid.replace("\\", "/") and item.get_closest_marker("mobile") is None:
            item.add_marker(skip)


def pytest_sessionfinish(session: pytest.Session) -> None:
    """Sum up every axe scan of the run."""
    if _AXE_SCANS:
        write_summary(REPORTS / "axe-summary.json", _AXE_SCANS)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]) -> Iterator[Any]:
    """Keep a screenshot of the moment a test failed."""
    report = yield
    driver = getattr(item, "funcargs", {}).get("driver")
    if report.when == "call" and report.failed and driver is not None:
        steps = item.funcargs.get("steps")
        folder = steps.folder if steps is not None else REPORTS
        with contextlib.suppress(Exception):  # the browser may be what broke; the failure itself is already reported
            path = folder / "failure.png"
            driver.save_screenshot(str(path))
            allure.attach.file(str(path), name="failure", attachment_type=allure.attachment_type.PNG)
    return report


class Steps:
    """Numbered screenshots for one test, axe on each new page, and the optional demo pause."""

    def __init__(self, driver: Any, folder: Path, slowmo_ms: int, axe: AxeScanner, gate: bool) -> None:
        """Start an empty folder for this test's pictures."""
        self.driver, self.n, self.slowmo = driver, 0, slowmo_ms / 1000
        self.folder, self.axe, self.gate = folder, axe, gate
        self.folder.mkdir(parents=True, exist_ok=True)
        for old in [*self.folder.glob("*.png"), *self.folder.glob("axe-*.json")]:
            old.unlink()
        self.scanned: set[str] = set()

    def shot(self, step: str) -> None:
        """Save and attach a screenshot; scan the page with axe when it is one this test has not scanned yet."""
        self.n += 1
        name = re.sub(r"[^a-z0-9]+", "-", step.lower()).strip("-")
        path = self.folder / f"{self.n:02d}-{name}.png"
        self.driver.save_screenshot(str(path))
        allure.attach.file(str(path), name=f"{self.n:02d} {step}", attachment_type=allure.attachment_type.PNG)
        self._scan(name)
        if self.slowmo:
            time.sleep(self.slowmo)  # a deliberate pause so people can follow the demo; never used for waiting

    def _scan(self, name: str) -> None:
        parts = urlsplit(self.driver.current_url)
        page = f"{parts.path}?{parts.query}"
        if page in self.scanned:
            return
        violations = self.axe.scan(self.driver, page)
        if not self.driver.execute_script("return window.top === window"):
            return  # not scanned (inside the sign-in frame); try again on the next step
        self.scanned.add(page)
        _AXE_SCANS.append(self.axe.scans[-1])
        report = json.dumps({"page": page, "violations": violations}, indent=2)
        (self.folder / f"axe-{self.n:02d}-{name}.json").write_text(report, encoding="utf-8")
        allure.attach(report, name=f"axe {page}", attachment_type=allure.attachment_type.JSON)
        blocking = AxeScanner.blocking(violations)
        if self.gate and blocking:
            pytest.fail(f"axe found serious/critical issues on {page}: {[v['id'] for v in blocking]}")


@pytest.fixture(scope="session")
def base_url(pytestconfig: pytest.Config) -> str:
    """Where the stack answers."""
    return str(pytestconfig.getoption("--base-url") or DEFAULT_URL).rstrip("/")


@pytest.fixture(scope="session")
def device(pytestconfig: pytest.Config) -> str:
    """desktop or mobile."""
    return str(pytestconfig.getoption("--device"))


@pytest.fixture(scope="session")
def axe_source(pytestconfig: pytest.Config) -> str:
    """axe-core's script; the suite refuses to run without it (it scans every page)."""
    path = find_axe(pytestconfig.getoption("--axe-js"), ROOT)
    if path is None:
        pytest.fail("axe-core not found: run `npm ci` in web/ or pass --axe-js path/to/axe.min.js")
    return path.read_text(encoding="utf-8")


@pytest.fixture
def case_id(request: pytest.FixtureRequest, device: str) -> str:
    """The test's catalogue case, plus -mobile on the mobile run (its own picture folder)."""
    marker = request.node.get_closest_marker("tc")
    case = marker.args[0] if marker else request.node.name
    return case if device == "desktop" else f"{case}-{device}"


@pytest.fixture
def download_dir(case_id: str) -> Path:
    """An empty folder the browser downloads into."""
    folder = REPORTS / case_id / "downloads"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        old.unlink()
    return folder


@pytest.fixture
def driver(pytestconfig: pytest.Config, device: str, download_dir: Path) -> Iterator[webdriver.Chrome]:
    """A fresh Chrome for each test, headless unless --headed.

    The test fails at its end when a page needed something that the site's policy refuses (P5-19).
    """
    profile = DEVICES[device]
    options = webdriver.ChromeOptions()
    if not pytestconfig.getoption("--headed"):
        options.add_argument("--headless=new")
    options.add_argument(f"--window-size={profile['window']}")
    if "emulation" in profile:
        options.add_experimental_option("mobileEmulation", profile["emulation"])
    options.add_experimental_option(
        "prefs", {"download.default_directory": str(download_dir), "download.prompt_for_download": False}
    )
    options.set_capability("goog:loggingPrefs", {"browser": "SEVERE"})
    browser = webdriver.Chrome(options=options)
    browser.set_page_load_timeout(90)  # a sleeping free server takes up to a minute to wake
    browser.set_script_timeout(30)  # axe-core on a full page
    yield browser
    refused = refused_by_policy(browser)
    browser.quit()
    assert refused == [], "the Content-Security-Policy refused something a page needs"


@pytest.fixture
def steps(driver: webdriver.Chrome, case_id: str, pytestconfig: pytest.Config, axe_source: str) -> Steps:
    """Screenshots and axe scans for this test."""
    scanner = AxeScanner(axe_source)
    return Steps(
        driver, REPORTS / case_id, pytestconfig.getoption("--slowmo"), scanner, pytestconfig.getoption("--a11y-gate")
    )


@pytest.fixture
def stack(base_url: str) -> Iterator[Stack]:
    """The stack's API, for setup and for checks outside the browser."""
    api = Stack(base_url)
    yield api
    api.close()


def sign_in_browser(driver: webdriver.Chrome, base_url: str, account: Account) -> None:
    """Give the browser the account's session cookie, as signing in would."""
    driver.get(f"{base_url}/health")  # a cookie can only be set for the page's own site
    driver.add_cookie({"name": SESSION_COOKIE, "value": account.session, "path": "/"})


@pytest.fixture
def user(driver: webdriver.Chrome, base_url: str, stack: Stack) -> Account:
    """A verified user, signed in in the browser."""
    account = stack.sign_up()
    sign_in_browser(driver, base_url, account)
    return account


@pytest.fixture
def seller(driver: webdriver.Chrome, base_url: str, stack: Stack, photo: Path) -> tuple[Account, dict[str, Any]]:
    """A verified user with a brand and a product with a photo, signed in in the browser."""
    account, product = stack.seller(photo=photo)
    sign_in_browser(driver, base_url, account)
    return account, product


@pytest.fixture
def new_email_address() -> str:
    """A fresh address on the reserved test domain."""
    return new_email()


@pytest.fixture(scope="session")
def photo() -> Path:
    """The 800x800 product photo fixture."""
    return FIXTURES / "product-800.jpg"
