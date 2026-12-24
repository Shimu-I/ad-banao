"""Profile page, "Your data and account": the delete dialog opens in view and the account really goes (E2E-AUTH-001)."""

import time

import pytest
from selenium.common.exceptions import TimeoutException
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
    cover = (
        "const b=document.querySelector('[data-testid=\"delete-open\"]');"
        "b.scrollIntoView({block: 'center', behavior: 'instant'});"
        "const r=b.getBoundingClientRect();"
        "const e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);"
        "return e && b.contains(e) ? '' : (e ? e.tagName + '.' + e.className : 'nothing at the point');"
    )
    # the page is still settling for a moment (fonts, the avatar), so ask until the button is the top element
    try:
        wait(lambda d: d.execute_script(cover) == "")
    except TimeoutException:
        raise AssertionError(f"something covers the delete button: {driver.execute_script(cover)}") from None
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

    time.sleep(4)  # it must stay open while the person reads it
    assert box.is_displayed(), "the delete warning closed by itself"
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


@pytest.mark.tc("E2E-AUTH-006")
def test_export_and_import_really_move_the_work(driver, base_url, seller, steps, tmp_path):
    account, product = seller
    exported = account.get("/users/me/export")
    assert exported.status_code == 200, exported.text
    assert exported.content[:2] == b"PK", "the backup is a zip file"
    backup = tmp_path / "backup.zip"
    backup.write_bytes(exported.content)

    driver.get(f"{base_url}/next/profile")
    file_input = WebDriverWait(driver, 30).until(
        ec.presence_of_element_located((By.CSS_SELECTOR, '[data-testid="restore-file"]'))
    )
    file_input.send_keys(str(backup))
    note = WebDriverWait(driver, 30).until(
        lambda d: (
            lambda t: t if t.startswith(("Restored", "Could not")) else False
        )(d.find_element(By.CSS_SELECTOR, '[data-testid="restore-note"]').text)
    )
    steps.shot("backup restored from the page")

    assert note.startswith("Restored"), note
    assert "1 brands" in note, note
    assert product["name"] == "Mustard Oil"
