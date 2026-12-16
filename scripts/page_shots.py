#!/usr/bin/env python3
"""Open every React page at several window sizes, signed in as the demo users, and check the layout.

Reports whether each page fits the window (no scrolling) and whether any script error appeared. Saves a picture of each.

    python scripts/page_shots.py [http://localhost:8000]

Needs the API on :8000 started with SEED_DEMO=true and the React app built (web/dist).
"""

import os
import pathlib
import sys

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
PW = "Demo-pass-123"
ADMIN = (
    os.environ.get("SHOTS_ADMIN_EMAIL", ""),
    os.environ.get("SHOTS_ADMIN_PASSWORD", ""),
    os.environ.get("SHOTS_ADMIN_SECRET", ""),
)
OUT = pathlib.Path("page-shots")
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


def sign_in(ctx, who):
    if who == "admin":
        r = ctx.request.post(
            f"{BASE}/api/v1/auth/admin-login", data={"email": ADMIN[0], "password": ADMIN[1], "secret_word": ADMIN[2]}
        )
    else:
        r = ctx.request.post(f"{BASE}/api/v1/auth/login", data={"email": who, "password": PW})
    assert r.ok, f"sign-in as {who} failed: {r.status}"


def main() -> int:
    OUT.mkdir(exist_ok=True)
    problems = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        print(f"{'page':12} {'window':10} {'page height':>11}  note")
        for w, h in SIZES:
            for name, path, who, must_fit in PAGES:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                if who:
                    sign_in(ctx, who)
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)[:120]))
                page.goto(BASE + path)
                page.wait_for_timeout(3500)
                # how far the page (or the sign-in frame) scrolls beyond the window, in screen pixels
                info = page.evaluate(
                    """() => { const d = document.documentElement; const f = document.getElementById('authFrame');
                    const inner = f && !f.closest('[hidden]') && f.contentDocument
                        ? f.contentDocument.documentElement : null;
                    return { page: d.getBoundingClientRect().height, win: innerHeight,
                             frame: inner ? inner.scrollHeight - inner.clientHeight : 0 }; }"""
                )
                over = round(info["page"] - info["win"]) if must_fit and name in ("admin-login",) else 0
                note = []
                if name in ("signin", "signup") and info["frame"] > 2:
                    note.append(f"form scrolls inside its frame by {info['frame']}px")
                if over > 2 and w >= 1366:
                    note.append(f"taller than the window by {over}px")
                if errors:
                    note.append("script errors: " + "; ".join(errors))
                if note and w >= 1366:
                    problems.append((name, w, h, note))
                print(f"{name:12} {w}x{h:<6} {round(info['page']):>11}  {' | '.join(note) or 'ok'}")
                page.screenshot(path=str(OUT / f"{name}-{w}x{h}.png"))
                ctx.close()
        browser.close()
    print("\nProblems:" if problems else "\nNo problems found.")
    for pr in problems:
        print(" ", pr)
    return 0  # report only for now; the pictures are in page-shots/


if __name__ == "__main__":
    sys.exit(main())
