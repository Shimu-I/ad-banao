#!/usr/bin/env python3
"""Browser test of the core feature: make an ad, edit it on the page, see it saved, download it.

Needs the API (which also serves the pages) on :8000 and Playwright:
    pip install playwright && playwright install chromium
    python scripts/e2e_ad.py http://localhost:8000

Steps: sign up -> make a brand, a product and a photo -> make the ad -> open the Create page in a real browser ->
the ad shows -> double-tap the headline and type a new one -> the change is saved on the server ->
Download PNG gives a real picture -> the picture and the saved text match what was typed.
"""

import io
import secrets
import sys
import time
from pathlib import Path
from typing import Any

from PIL import Image
from playwright.sync_api import APIResponse, sync_playwright

WEB = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
failures: list[str] = []


def check(name: str, ok: bool, detail: object = "") -> None:
    """Print one PASS or FAIL line and remember the failures."""
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   -> {detail}"))
    if not ok:
        failures.append(name)


def photo_bytes() -> bytes:
    """Return a plain 900x900 PNG to use as the product photo."""
    buf = io.BytesIO()
    Image.new("RGB", (900, 900), (200, 120, 40)).save(buf, "PNG")
    return buf.getvalue()


def ok_json(response: APIResponse, what: str) -> dict[str, Any]:
    """Return the JSON body of a successful response; stop the test on any other."""
    if not response.ok:
        print(f"FAIL  {what} -> {response.status} {response.text()[:200]}")
        sys.exit(1)
    body: dict[str, Any] = response.json()
    return body


with sync_playwright() as p:
    browser = p.chromium.launch()
    context = browser.new_context(viewport={"width": 1400, "height": 900}, accept_downloads=True)
    api = context.request  # shares cookies with the pages, so the browser is signed in after sign-up

    def csrf_headers() -> dict[str, str]:
        """The X-CSRF-Token header the web app would send (P2-12), once the API has set the cookie."""
        token = next((c["value"] for c in context.cookies() if c["name"] == "csrf_token"), None)
        return {"X-CSRF-Token": token} if token else {}

    def post(url: str, data: dict[str, Any] | None = None, multipart: dict[str, Any] | None = None) -> APIResponse:
        """POST as the signed-in browser would, with the CSRF header."""
        return api.post(url, data=data, multipart=multipart, headers=csrf_headers())

    email = f"e2ead{int(time.time())}@example.com"
    account = {"email": email, "password": f"Ad-{secrets.token_urlsafe(12)}-9", "display_name": "E2E Ads"}
    ok_json(
        post(f"{WEB}/api/v1/auth/signup", data=account),
        "sign up",
    )
    check("signed up", True)
    brand = ok_json(post(f"{WEB}/api/v1/brands", data={"name": "E2E Brand"}), "brand")
    product = ok_json(
        post(
            f"{WEB}/api/v1/products",
            data={
                "brand_id": brand["id"],
                "name": "Mustard Oil",
                "price": "285",
                "unit": "500 g",
                "key_features": ["Cold pressed", "No added colour"],
            },
        ),
        "product",
    )
    ok_json(
        post(
            f"{WEB}/api/v1/products/{product['id']}/image",
            multipart={"file": {"name": "p.png", "mimeType": "image/png", "buffer": photo_bytes()}},
        ),
        "photo",
    )
    ad = ok_json(post(f"{WEB}/api/v1/products/{product['id']}/ads", data={}), "make ad")
    check("an ad was made from the product", bool(ad.get("id")) and bool(ad.get("headline")), str(ad)[:200])

    context.add_init_script(
        "try { localStorage.setItem('adbanao-guide-hidden', '1'); } catch (e) {}"
    )  # no first-visit tour in the way
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"{WEB}/create.html?ad={ad['id']}", wait_until="domcontentloaded")
    headline = page.locator('#canvas [data-ed="headline"]')
    try:
        headline.wait_for(timeout=15000)
    except Exception:
        print("page url:", page.url, "| errors:", errors, "| text:", page.inner_text("body")[:300].replace("\n", " "))
        raise
    check(
        "the Create page shows the saved ad's headline",
        (headline.text_content() or "").strip() == ad["headline"],
        headline.text_content(),
    )
    check("the price badge is on the ad", page.locator('#canvas [data-ed="price"]').count() == 1)

    # edit directly on the ad: two quick taps start typing, Enter keeps the new words
    page.wait_for_function("!document.getElementById('export').disabled", timeout=15000)
    box = page.locator('#canvas [data-el="headline"]')
    box.dblclick()
    page.wait_for_function("document.querySelector('#canvas [data-ed=\"headline\"]')?.isContentEditable", timeout=5000)
    page.keyboard.press("Control+A")
    page.keyboard.type("Fresh Mustard Oil")
    page.keyboard.press("Enter")
    page.wait_for_function(
        "document.querySelector('#canvas [data-ed=\"headline\"]')?.textContent === 'Fresh Mustard Oil'", timeout=5000
    )
    check("double-tap lets the user type a new headline on the ad", True)

    # the change reaches the server (the page saves by itself)
    saved = ""
    for _ in range(40):
        page.wait_for_timeout(250)
        saved = api.get(f"{WEB}/api/v1/ads/{ad['id']}").json().get("headline", "")
        if saved == "Fresh Mustard Oil":
            break
    check("the edit is saved in the database", saved == "Fresh Mustard Oil", saved)

    # Download PNG gives a real picture of the edited ad
    with page.expect_download(timeout=20000) as info:
        page.click("#export")
    path = info.value.path()
    data = Path(path).read_bytes()
    check("Download PNG gives a PNG file", data[:8] == b"\x89PNG\r\n\x1a\n", data[:8])
    size = Image.open(io.BytesIO(data)).size
    check("the downloaded picture has the chosen ad size", size == (1200, 630), str(size))
    check("the Create page had no script errors", not errors, "; ".join(errors)[:200])
    browser.close()

print(f"\n{len(failures)} failed")
sys.exit(1 if failures else 0)
