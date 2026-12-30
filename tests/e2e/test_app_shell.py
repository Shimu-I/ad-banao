"""What a browser makes of the app around its pages: it can be installed, and it keeps still for who asks (P4-11)."""

import json
from urllib.parse import urljoin

import httpx
import pytest
from pages import CreatePage
from pages.base import Page, tid

# Elements whose animation or transition lasts longer than a blink, or never ends.
STILL_MOVING = """
const seconds = list => Math.max(...list.split(',').map(time => parseFloat(time) * (time.includes('ms') ? 0.001 : 1)));
return [...document.querySelectorAll('*')].flatMap(element => [null, '::before', '::after'].flatMap(part => {
  const style = getComputedStyle(element, part);
  const animated = style.animationName !== 'none'
    && (seconds(style.animationDuration) > 0.01 || style.animationIterationCount.includes('infinite'));
  const eased = seconds(style.transitionDuration) + seconds(style.transitionDelay) > 0.01;
  return animated || eased || style.scrollBehavior === 'smooth' ? [element.tagName + '.' + element.className + (part || '')] : [];
}));
"""


@pytest.mark.tc("E2E-APP-001")
def test_a_browser_accepts_the_manifest_and_its_icons(driver, base_url):
    driver.get(f"{base_url}/")
    answer = driver.execute_cdp_cmd("Page.getAppManifest", {})
    assert answer["url"] == f"{base_url}/manifest.webmanifest"
    assert answer["errors"] == []
    manifest = json.loads(answer["data"])
    assert urljoin(answer["url"], manifest["start_url"]) == f"{base_url}/dashboard"
    assert manifest["display"] == "standalone"
    for icon in manifest["icons"]:
        served = httpx.get(urljoin(answer["url"], icon["src"]))
        assert (served.status_code, served.headers["content-type"]) == (200, icon["type"])


@pytest.mark.tc("E2E-APP-001")
@pytest.mark.mobile
@pytest.mark.usefixtures("user")
def test_nothing_moves_for_people_who_ask_for_less_motion(driver, base_url):
    driver.get(f"{base_url}/")
    Page(driver, base_url).wait().until(lambda d: d.execute_script("return !!document.querySelector('h1')"))
    assert driver.execute_script(STILL_MOVING) != [], "the page moves by itself, or this test sees nothing"
    driver.execute_cdp_cmd(
        "Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}
    )
    assert driver.execute_script(STILL_MOVING) == []
    for path in ("dashboard", "profile"):
        driver.get(f"{base_url}/{path}")
        Page(driver, base_url).wait().until(lambda d: d.execute_script("return !!document.querySelector('h1')"))
        assert driver.execute_script(STILL_MOVING) == [], path
    CreatePage(driver, base_url).open()
    assert driver.execute_script(STILL_MOVING) == [], "create"


@pytest.mark.tc("E2E-APP-001")
@pytest.mark.mobile
@pytest.mark.usefixtures("user")
def test_the_name_of_the_app_and_the_buttons_of_the_top_bar_do_not_overlap(driver, base_url):
    for path in ("dashboard", "create", "profile"):
        driver.get(f"{base_url}/{path}")
        Page(driver, base_url).wait().until(lambda d: d.find_elements(*tid("lang-toggle")))
        gap = driver.execute_script("""
          const brand = document.querySelector('header a[href="/"], header a');
          const right = Math.max(...[brand, ...brand.querySelectorAll('*')].map(e => e.getBoundingClientRect().right));
          return document.querySelector('[data-testid="lang-toggle"]').getBoundingClientRect().left - right;
        """)
        assert gap >= 0, f"{path}: the switch lies {-gap:.0f} px over the name"
