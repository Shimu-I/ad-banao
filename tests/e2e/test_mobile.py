"""The journey from an empty form to an approved ad on a phone (E2E-MOB-001)."""

import pytest
from pages import AdPage, CreatePage, DashboardPage

SIDEWAYS = "return document.documentElement.scrollWidth - document.documentElement.clientWidth"
PHONE = {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True}
# Controls that a finger cannot reach: outside the page's width, or with no size at all.
OUT_OF_REACH = """
return [...document.querySelectorAll('button, a[href], input, select, textarea, summary')]
  .filter(e => e.checkVisibility({checkOpacity: true, checkVisibilityCSS: true}))
  .filter(e => { const r = e.getBoundingClientRect(); return r.width && r.height && (r.right < 1 || r.left > innerWidth - 1); })
  .map(e => e.dataset.testid || e.id || e.textContent.trim());
"""


@pytest.mark.tc("E2E-MOB-001")
@pytest.mark.usefixtures("user")
def test_the_whole_journey_on_a_phone(driver, base_url, photo, steps):
    driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", PHONE)

    def fits(step: str) -> None:
        steps.shot(step)
        assert driver.execute_script("return innerWidth") == PHONE["width"], step
        assert driver.execute_script(SIDEWAYS) <= 1, step
        assert driver.execute_script(OUT_OF_REACH) == [], step

    create = CreatePage(driver, base_url).open()
    fits("create page")
    create.fill_product("Shonar Gram", "Mustard Oil", "285", photo)
    create.create_ad()
    create.wait_check_result("verified")
    fits("ad made")
    create.approve()
    create.wait_enabled("download")
    fits("ad approved")
    ad_id = create.ad_id()

    DashboardPage(driver, base_url).open().wait_loaded().wait_cards(1)
    fits("gallery")
    page = AdPage(driver, base_url).open(ad_id)
    page.wait_status("approved")
    page.wait().until(lambda d: page.is_enabled("download") and page.is_enabled("share"))
    fits("ad page")
