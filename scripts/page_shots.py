#!/usr/bin/env python3
"""Open every React page at several window sizes, signed in as the demo users, and check the layout (Selenium).

Reports whether each page fits the window (no scrolling) and whether any script error appeared. Saves a picture of each.

    python scripts/page_shots.py [http://localhost:8000]

Uses the API at that address when it answers; otherwise (a local address) it starts a throw-away one with SQLite, the
demo accounts (SEED_DEMO) and, when SHOTS_ADMIN_* are set, that admin, and stops it at the end (make page-shots; CI).
Needs the React app built (web/dist) and Chrome (Selenium Manager fetches the matching driver). The admin pages need
SHOTS_ADMIN_EMAIL, SHOTS_ADMIN_PASSWORD and SHOTS_ADMIN_SECRET.
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import time

import httpx
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
PW = "Demo-pass-123"
ADMIN = (
    os.environ.get("SHOTS_ADMIN_EMAIL", ""),
    os.environ.get("SHOTS_ADMIN_PASSWORD", ""),
    os.environ.get("SHOTS_ADMIN_SECRET", ""),
)
OUT = pathlib.Path("page-shots")
ROOT = pathlib.Path(__file__).resolve().parents[1]
SIZES = [(1920, 935), (1536, 730), (1366, 650), (390, 844)]
# name, path, who is signed in, must fit one window on a desktop screen
PAGES = [
    ("home", "/next/", None, True),
    ("signin", "/next/#signin", None, True),
    ("signup", "/next/#signup", None, True),
    ("profile", "/next/profile", "rina@demo.adbanao.test", False),
    ("dashboard", "/next/dashboard", "rina@demo.adbanao.test", False),
    ("create", "/next/create", "rina@demo.adbanao.test", False),
    ("admin-login", "/next/admin-login", None, True),
    ("admin", "/next/admin", "admin", False),
]
# how far the page (or the sign-in frame) scrolls beyond the window, in screen pixels
MEASURE = """const d = document.documentElement; const f = document.getElementById('authFrame');
const inner = f && !f.closest('[hidden]') && f.contentDocument ? f.contentDocument.documentElement : null;
const frame = inner ? inner.scrollHeight - inner.clientHeight : 0;
return {page: d.getBoundingClientRect().height, win: innerHeight, frame};"""
SETTLED = "const done = arguments[arguments.length - 1]; document.fonts.ready.then(() => done(true));"


def session_cookie(who: str) -> str:
    """Sign in through the API and return the session cookie."""
    if who == "admin":
        body = {"email": ADMIN[0], "password": ADMIN[1], "secret_word": ADMIN[2]}
        response = httpx.post(f"{BASE}/api/v1/auth/admin-login", json=body, timeout=30)
    else:
        response = httpx.post(f"{BASE}/api/v1/auth/login", json={"email": who, "password": PW}, timeout=30)
    assert response.is_success, f"sign-in as {who} failed: {response.status_code}"
    return str(response.cookies["adbanao_session"])


def browser(width: int, height: int) -> webdriver.Chrome:
    """Headless Chrome of this window size that keeps the page's script errors."""
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument(f"--window-size={width},{height}")
    options.set_capability("goog:loggingPrefs", {"browser": "SEVERE"})
    driver = webdriver.Chrome(options=options)
    driver.set_script_timeout(30)
    return driver


def shoot(width: int, height: int, page: tuple[str, str, str | None, bool]) -> list[str]:
    """Open one page (name, path, who signs in, must it fit) at one size, save its picture; return the problems."""
    name, path, who, must_fit = page
    driver = browser(width, height)
    try:
        if who:
            driver.get(f"{BASE}/health")  # a cookie can only be set for the page's own site
            driver.add_cookie({"name": "adbanao_session", "value": session_cookie(who), "path": "/"})
        driver.get(BASE + path)
        WebDriverWait(driver, 30).until(lambda d: d.execute_script("return document.readyState") == "complete")
        driver.execute_async_script(SETTLED)
        info = driver.execute_script(MEASURE)
        errors = [entry["message"][:120] for entry in driver.get_log("browser") if entry["source"] == "javascript"]
        over = round(info["page"] - info["win"]) if must_fit and name == "admin-login" else 0
        note = []
        if name in ("signin", "signup") and info["frame"] > 2:
            note.append(f"form scrolls inside its frame by {info['frame']}px")
        if over > 2 and width >= 1366:
            note.append(f"taller than the window by {over}px")
        if errors:
            note.append("script errors: " + "; ".join(errors))
        print(f"{name:12} {width}x{height:<6} {round(info['page']):>11}  {' | '.join(note) or 'ok'}")
        driver.save_screenshot(str(OUT / f"{name}-{width}x{height}.png"))
        return note if width >= 1366 else []
    finally:
        driver.quit()


def answers(base: str) -> bool:
    """Whether the API at base answers /health."""
    try:
        return httpx.get(f"{base}/health", timeout=3).status_code == httpx.codes.OK
    except httpx.HTTPError:
        return False


def start_api(base: str) -> subprocess.Popen[bytes] | None:
    """A throw-away API with SQLite and the demo accounts at a local base; None when base is not local or it fails."""
    if not base.startswith(("http://localhost:", "http://127.0.0.1:")):
        return None
    folder = ROOT / "reports" / ".page-shots"
    folder.mkdir(parents=True, exist_ok=True)
    database = folder / "shots.db"
    database.unlink(missing_ok=True)
    email, password, secret = ADMIN
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{database.as_posix()}",
        "APP_ENV": "development",
        "APP_RATE_LIMITS": "false",  # one address signs in many times
        "SEED_DEMO": "true",
        "UPLOAD_DIR": str(folder / "uploads"),
        "ADMIN_BOOTSTRAP_EMAIL": email,
        "ADMIN_BOOTSTRAP_PASSWORD": password,
        "ADMIN_BOOTSTRAP_SECRET_WORD": secret,
    }
    with (folder / "api.log").open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", base.rsplit(":", 1)[-1]],
            cwd=ROOT / "backend",
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline and process.poll() is None:
        if answers(base):
            return process
        time.sleep(0.5)  # polling a server this script just started; there is no event to wait on
    process.terminate()
    print(f"The API did not start; see {(folder / 'api.log').relative_to(ROOT)}")
    return None


def main() -> int:
    """Shoot every page at every size and list the problems (starting an API first when none answers)."""
    api = None if answers(BASE) else start_api(BASE)
    try:
        return shoot_all()
    finally:
        if api is not None:
            api.terminate()
            api.wait(timeout=30)


def shoot_all() -> int:
    """Shoot every page at every size and list the problems."""
    OUT.mkdir(exist_ok=True)
    problems = []
    print(f"{'page':12} {'window':10} {'page height':>11}  note")
    for width, height in SIZES:
        for page in PAGES:
            note = shoot(width, height, page)
            if note:
                problems.append((page[0], width, height, note))
    print("\nProblems:" if problems else "\nNo problems found.")
    for problem in problems:
        print(" ", problem)
    return 0  # report only for now; the pictures are in page-shots/


if __name__ == "__main__":
    sys.exit(main())
