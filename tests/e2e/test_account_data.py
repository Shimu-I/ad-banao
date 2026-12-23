"""Profile page, "Your data and account": the delete dialog opens in view and the account really goes (E2E-AUTH-001)."""

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.ui import WebDriverWait
from support.stack import PASSWORD

PROBE = """
const box = document.querySelector('[data-testid="delete-warn"]');
if (!box) return {found: false};
const r = box.getBoundingClientRect();
const cs = getComputedStyle(box);
const back = box.parentElement ? getComputedStyle(box.parentElement) : null;
const mid = document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(r.height / 2, 40));
return {found: true, rect: [r.left, r.top, r.width, r.height], viewport: [innerWidth, innerHeight],
  display: cs.display, visibility: cs.visibility, opacity: cs.opacity, background: cs.backgroundColor,
  parentPosition: back && back.position, parentZ: back && back.zIndex, parentTag: box.parentElement.className,
  grandparent: box.parentElement.parentElement && box.parentElement.parentElement.tagName,
  top: mid && (mid.tagName + '.' + mid.className), inside: !!mid && box.contains(mid), color: cs.color,
  title: getComputedStyle(box.querySelector('h2')).color, titleRect: box.querySelector('h2').getBoundingClientRect().toJSON()};
"""


@pytest.mark.tc("E2E-AUTH-001")
@pytest.mark.usefixtures("user")
def test_the_delete_dialog_is_in_view_and_deleting_works(driver, base_url, stack, user, steps):
    def wait(cond):
        return WebDriverWait(driver, 30).until(cond)

    driver.get(f"{base_url}/next/profile")
    open_button = wait(ec.element_to_be_clickable((By.CSS_SELECTOR, '[data-testid="delete-open"]')))
    driver.execute_script("arguments[0].scrollIntoView({block: 'center', behavior: 'instant'})", open_button)
    over = driver.execute_script(
        "const r=arguments[0].getBoundingClientRect();"
        "const e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);"
        "const chain=[];for(let n=e;n&&chain.length<6;n=n.parentElement){chain.push(n.tagName+'.'+n.className+'#'+n.id);}"
        "return {chain, rect:[r.left,r.top,r.width,r.height], vp:[innerWidth,innerHeight]};",
        open_button,
    )
    assert over["chain"] and over["chain"][0].startswith("BUTTON"), f"something covers the delete button: {over}"
    open_button.click()
    wait(ec.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="delete-warn"]')))
    steps.shot("first delete warning")
    probe = driver.execute_script(PROBE)
    box = driver.find_element(By.CSS_SELECTOR, '[data-testid="delete-warn"]')
    assert box.is_displayed(), f"the dialog is in the page but not displayed: {probe}"
    assert probe["inside"], f"something else is drawn over the dialog: {probe}"
    assert probe["background"] != probe["color"], f"the dialog text and background are the same colour: {probe}"
    x, y, w, h = probe["rect"]
    vw, vh = probe["viewport"]
    assert x >= 0 and x + w <= vw + 1 and y >= 0 and y + min(h, 100) <= vh, f"the dialog is outside the view: {probe}"

    driver.find_element(By.CSS_SELECTOR, '[data-testid="delete-continue"]').click()
    wait(ec.visibility_of_element_located((By.CSS_SELECTOR, '[data-testid="delete-password"]'))).send_keys(PASSWORD)
    driver.find_element(By.CSS_SELECTOR, '[data-testid="delete-word"]').send_keys("DELETE")
    driver.find_element(By.CSS_SELECTOR, '[data-testid="delete-sure"]').click()
    steps.shot("last warning filled in")
    driver.find_element(By.CSS_SELECTOR, '[data-testid="delete-confirm"]').click()
    wait(lambda d: "/next/profile" not in d.current_url)
    steps.shot("after deleting")

    assert (
        stack.client().post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD}).status_code == 401
    )
