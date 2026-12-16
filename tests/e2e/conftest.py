"""Selenium 4 end-to-end tests (docs/testing/e2e-selenium.md, cases marked P0*).

Run against a stack that is already up (API serving the built web app at /next/):

    pytest tests/e2e --base-url http://localhost:8000            # headless Chrome
    pytest tests/e2e --headed --slowmo 300                        # visible browser, slowed down for a demo

Selenium Manager downloads the matching chromedriver. A screenshot is saved after every step to
reports/e2e/<case id>/<nn>-<step>.png. The live smoke case (E2E-SMOKE-001) needs SMOKE_EMAIL and SMOKE_PASSWORD in the
environment; they are never written to a file.
"""

import re
import time
import uuid
from pathlib import Path

import pytest

pytest.importorskip("selenium")

from selenium import webdriver  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports" / "e2e"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def pytest_addoption(parser):
    group = parser.getgroup("e2e")
    group.addoption("--base-url", default="http://localhost:8000", help="where the stack runs (API + web at /next/)")
    group.addoption("--headed", action="store_true", help="show the browser")
    group.addoption("--slowmo", type=int, default=0, help="pause in ms after each step, for demos")
    group.addoption("--window-size", default="1366,900")


class Steps:
    """Numbered screenshots for one test, and the optional demo pause."""

    def __init__(self, driver, case: str, slowmo_ms: int):
        self.driver, self.n, self.slowmo = driver, 0, slowmo_ms / 1000
        self.folder = REPORTS / case
        self.folder.mkdir(parents=True, exist_ok=True)
        for old in self.folder.glob("*.png"):
            old.unlink()

    def shot(self, step: str) -> None:
        self.n += 1
        name = re.sub(r"[^a-z0-9]+", "-", step.lower()).strip("-")
        self.driver.save_screenshot(str(self.folder / f"{self.n:02d}-{name}.png"))
        if self.slowmo:
            time.sleep(self.slowmo)  # a deliberate pause so people can follow the demo; never used for waiting


@pytest.fixture(scope="session")
def base_url(pytestconfig) -> str:
    return pytestconfig.getoption("--base-url").rstrip("/")


@pytest.fixture()
def case_id(request) -> str:
    marker = request.node.get_closest_marker("tc")
    return marker.args[0] if marker else request.node.name


@pytest.fixture()
def download_dir(case_id) -> Path:
    folder = REPORTS / case_id / "downloads"
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        old.unlink()
    return folder


@pytest.fixture()
def driver(pytestconfig, download_dir):
    options = webdriver.ChromeOptions()
    if not pytestconfig.getoption("--headed"):
        options.add_argument("--headless=new")
    options.add_argument(f"--window-size={pytestconfig.getoption('--window-size')}")
    options.add_experimental_option(
        "prefs", {"download.default_directory": str(download_dir), "download.prompt_for_download": False}
    )
    browser = webdriver.Chrome(options=options)
    browser.set_page_load_timeout(90)  # a sleeping free server takes up to a minute to wake
    yield browser
    browser.quit()


@pytest.fixture()
def steps(driver, case_id, pytestconfig) -> Steps:
    return Steps(driver, case_id, pytestconfig.getoption("--slowmo"))


@pytest.fixture()
def new_email() -> str:
    return f"e2e+{uuid.uuid4().hex[:12]}@adbanao.test"


@pytest.fixture(scope="session")
def photo() -> Path:
    return FIXTURES / "product-800.jpg"
