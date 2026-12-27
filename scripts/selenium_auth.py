#!/usr/bin/env python3
"""Selenium browser test of the real sign-up, sign-in and sign-out screens.

Needs the API (which also serves the pages) on :8000, Chrome, and Selenium:
    pip install selenium
    python scripts/selenium_auth.py http://localhost:8000
Add --show to watch the browser (otherwise it runs without a window).
"""

import sys
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.ui import WebDriverWait

args = [a for a in sys.argv[1:] if not a.startswith("--")]
WEB = (args[0] if args else "http://localhost:8000").rstrip("/")
email = f"selenium{int(time.time())}@example.com"
password = "blue-River-42"
failures: list[str] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    """Print one PASS or FAIL line and remember the failures."""
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   -> {detail}"))
    if not ok:
        failures.append(name)


opts = webdriver.ChromeOptions()
if "--show" not in sys.argv:
    opts.add_argument("--headless=new")
opts.add_argument("--no-sandbox")
opts.add_argument("--window-size=1280,900")
driver = webdriver.Chrome(options=opts)
wait = WebDriverWait(driver, 15)


def signed_in_badge() -> None:
    """Wait until the page header shows the signed-in avatar."""
    wait.until(ec.presence_of_element_located((By.CSS_SELECTOR, "#avatarWrap.on")))


def tid(name: str) -> tuple[str, str]:
    """The locator of an element with this data-testid."""
    return By.CSS_SELECTOR, f'[data-testid="{name}"]'


def type_into(name: str, text: str) -> None:
    """Clear a visible input box and type text into it."""
    box = wait.until(ec.visibility_of_element_located(tid(name)))
    box.clear()
    box.send_keys(text)


try:
    # sign up with a bad email first: the form must explain it
    driver.get(f"{WEB}/next/signup")
    type_into("signup-email", "not-an-email")
    type_into("signup-password", "short")
    driver.find_element(*tid("signup-submit")).click()
    time.sleep(1)
    check("bad email is explained on the form", bool(driver.find_element(*tid("signup-email-error")).text.strip()))

    # real sign up
    type_into("signup-email", email)
    type_into("signup-password", password)
    box = driver.find_element(*tid("signup-terms"))
    if not box.is_selected():
        box.click()
    driver.find_element(*tid("signup-submit")).click()
    signed_in_badge()
    check("sign up opens the dashboard signed in", True)

    # sign out through the server, then sign in with a wrong and the right password
    driver.execute_script("fetch('/api/v1/auth/logout',{method:'POST',credentials:'include'})")
    time.sleep(1)
    driver.get(f"{WEB}/next/signin")
    type_into("signin-email", email)
    type_into("signin-password", "wrong-pass-1")
    driver.find_element(*tid("signin-submit")).click()
    wait.until(lambda d: "Incorrect" in d.find_element(*tid("signin-error")).text)
    check("wrong password is refused with a message", True)

    type_into("signin-password", password)
    driver.find_element(*tid("signin-submit")).click()
    signed_in_badge()
    check("sign in opens the dashboard signed in", True)

    # the session really exists on the server
    me = driver.execute_async_script(
        "const done = arguments[arguments.length - 1];"
        "fetch('/api/v1/users/me',{credentials:'include'}).then(r => r.json().then(b => done([r.status, b.email])));"
    )
    check("the server knows who is signed in", me[0] == 200 and me[1] == email, str(me))

    # sign out, then the account area is closed
    driver.execute_script("fetch('/api/v1/auth/logout',{method:'POST',credentials:'include'})")
    time.sleep(1)
    status = driver.execute_async_script(
        "const done = arguments[arguments.length - 1];"
        "fetch('/api/v1/users/me',{credentials:'include'}).then(r => done(r.status));"
    )
    check("after sign out the account area is closed (401)", status == 401, str(status))
except Exception as exc:
    check("test ran without crashing", False, repr(exc))
finally:
    driver.quit()

print(f"\n{'all passed' if not failures else 'FAILED: ' + ', '.join(failures)}")
sys.exit(1 if failures else 0)
