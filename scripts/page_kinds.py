#!/usr/bin/env python3
"""Lists which pages are real React and which are still old markup, as the browser sees them.

Every page marks <body data-page="react"> or <body data-page="legacy"> (web/src/lib/usePageKind.ts).
This opens each page, reads the mark, prints the list and exits 1 when a page is not what EXPECTED says.
Change EXPECTED when a page is moved to React. The goal is every page "react".

    python scripts/page_kinds.py http://localhost:8000
"""
import os
import sys

from playwright.sync_api import sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
PW = "Demo-pass-123"
ADMIN = (os.environ.get("SHOTS_ADMIN_EMAIL", ""), os.environ.get("SHOTS_ADMIN_PASSWORD", ""), os.environ.get("SHOTS_ADMIN_SECRET", ""))
# page, who is signed in, what it must be
EXPECTED = [
    ("/", None, "legacy"),
    ("/create", "rina@demo.adbanao.test", "legacy"),
    ("/profile", "rina@demo.adbanao.test", "react"),
    ("/dashboard", "rina@demo.adbanao.test", "react"),
    ("/admin-login", None, "react"),
    ("/admin", "admin", "react"),
    ("/privacy", None, "react"),
]


def sign_in(ctx, who):
    if who == "admin":
        r = ctx.request.post(f"{BASE}/api/v1/auth/admin-login", data={"email": ADMIN[0], "password": ADMIN[1], "secret_word": ADMIN[2]})
    else:
        r = ctx.request.post(f"{BASE}/api/v1/auth/login", data={"email": who, "password": PW})
    assert r.ok, f"sign-in as {who} failed: {r.status}"


def main() -> int:
    bad = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for path, who, want in EXPECTED:
            ctx = browser.new_context()
            ctx.add_init_script("try { localStorage.setItem('adbanao-guide-hidden', '1'); } catch (e) {}")
            if who:
                sign_in(ctx, who)
            page = ctx.new_page()
            page.goto(f"{BASE}/next{path}", wait_until="networkidle")
            try:
                page.wait_for_function("document.body.dataset.page", timeout=8000)
            except Exception:
                pass
            got = page.evaluate("document.body.dataset.page || 'none'")
            ok = got == want
            bad += not ok
            print(f"{'OK  ' if ok else 'FAIL'}  /next{path:<13} is {got:<7} (expected {want})")
            ctx.close()
        browser.close()
    n_react = sum(1 for e in EXPECTED if e[2] == "react")
    print(f"\n{n_react} of {len(EXPECTED)} pages are real React.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
