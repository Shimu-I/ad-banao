"""A tap during the animation of a page change reaches the page (the proposed case is E2E-UI-TAP)."""

import pytest
from pages.base import tid
from pages.create import CreatePage
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support import expected_conditions as ec

FREEZE = """
const done = arguments[0];
const change = document.startViewTransition(() => undefined);
change.ready.then(() => {
  const moving = document.getAnimations().filter((one) => one.effect.pseudoElement?.startsWith("::view-transition"));
  moving.forEach((one) => one.pause());
  done(moving.length);
});
"""


@pytest.mark.mobile
def test_a_tap_during_a_page_change_is_not_lost(driver, base_url, user):
    page = CreatePage(driver, base_url)
    driver.get(f"{base_url}/create")
    page.visible("guide-skip")
    assert driver.execute_async_script(FREEZE) > 0  # the animation stands still until the end of this test

    # A real tap at that place: element.click() would refuse, because the browser shows a picture of the page there.
    ActionChains(driver).move_to_element(page.present("guide-skip")).click().perform()

    page.wait(5).until(ec.invisibility_of_element_located(tid("guide-skip")))
