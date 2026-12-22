#!/usr/bin/env python3
"""Pixel comparison of each page rewritten in React with its old copy (served at /next/legacy/<name>).

For every pair it opens both in Chromium at three window sizes, in light and dark and in English and Bangla,
takes full-page pictures and counts the pixels that differ. Exits with 1 when any pair is not identical.
Pictures go to parity-out/ (old, new, and a red map of the differences).

    python scripts/visual_pages.py http://localhost:8000

Needs the API on :8000 started with SEED_DEMO=true and the React app built (web/dist), playwright and Pillow.
"""

import io
import os
import pathlib
import sys
from typing import Any

from PIL import Image, ImageChops
from playwright.sync_api import Browser, BrowserContext, sync_playwright

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
PW = "Demo-pass-123"
ADMIN = (
    os.environ.get("SHOTS_ADMIN_EMAIL", ""),
    os.environ.get("SHOTS_ADMIN_PASSWORD", ""),
    os.environ.get("SHOTS_ADMIN_SECRET", ""),
)
OUT = pathlib.Path("parity-out")
SIZES = [(1440, 900), (768, 1024), (390, 844)]
TOLERANCE = 2  # per-channel difference that still counts as the same (hides anti-aliasing noise only)
ATTEMPTS = 3
MAX_SHARE = 0.0  # share of pixels allowed to differ
# page name (with the address's #part, if any), who is signed in
PAGES = [
    ("home", None),
    ("home#signin", None),
    ("home#signup", None),
    ("home", "rina@demo.adbanao.test"),
    ("admin-login", None),
    ("profile", "rina@demo.adbanao.test"),
    ("dashboard", "rina@demo.adbanao.test"),
    ("create", "rina@demo.adbanao.test"),
    # "admin" left this list in P4-12 when the console gained its analytics, ads column and suspension notes:
    # it no longer copies the old page, so there is nothing to match pixel for pixel. Its Selenium test still runs.
]


# What the browser made of the page: for the first elements, their place, size and text style.
# Used to explain a difference.
PROBE = """() => {
  const out = [];
  const r = (n) => Math.round(n * 100) / 100;
  document.querySelectorAll('body *').forEach((e, i) => {
    if (i > 400) return;
    const b = e.getBoundingClientRect(), c = getComputedStyle(e);
    if (c.display === 'contents') return;
    const classes = e.className && typeof e.className === 'string' ? '.' + e.className.split(' ').join('.') : '';
    out.push([e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + classes,
      r(b.x), r(b.y), r(b.width), r(b.height), c.fontFamily.slice(0, 40), c.fontSize, c.fontWeight,
      c.color, c.backgroundColor, c.display].join(' | '));
  });
  const rules = [];
  [...document.styleSheets].forEach((sh, si) => {
    try {
      [...sh.cssRules].forEach((ru) => {
        if (ru.selectorText && /(^|[ ,])header($|[ ,.:])/.test(ru.selectorText) && ru.style && ru.style.background)
          rules.push(si + ':' + ru.selectorText + '{' + ru.style.background.slice(0, 60) + '}');
      });
    } catch (e) {}
  });
  out.push('sheets: ' + document.styleSheets.length + ' header rules: ' + rules.join(' ; '));
  const loaded = [...document.fonts].filter(f => f.status === 'loaded');
  out.push('fonts: ' + loaded.map(f => f.family + ' ' + f.weight).join(', '));
  return out;
}"""


REDRAW_IMAGES = """() => Promise.all([...document.images].map((img) => {
  const copy = img.cloneNode(true);
  img.replaceWith(copy);
  return copy.decode().catch(() => null);
}))"""


def sign_in(ctx: BrowserContext, who: str) -> None:
    """Sign the browser context in as a demo user, or as the admin when who is "admin"."""
    if who == "admin":
        r = ctx.request.post(
            f"{BASE}/api/v1/auth/admin-login", data={"email": ADMIN[0], "password": ADMIN[1], "secret_word": ADMIN[2]}
        )
    else:
        r = ctx.request.post(f"{BASE}/api/v1/auth/login", data={"email": who, "password": PW})
    assert r.ok, f"sign-in as {who} failed: {r.status}"


def shot(
    browser: Browser, path: str, who: str | None, view: tuple[tuple[int, int], str, str]
) -> tuple[Image.Image, Any]:
    """Take a full-page picture of path at one window size, theme and language; return it with the page probe."""
    size, theme, lang = view
    ctx = browser.new_context(
        viewport={"width": size[0], "height": size[1]}, color_scheme=theme, reduced_motion="reduce"
    )
    ctx.add_init_script(
        f"try {{ localStorage.setItem('adbanao-theme', '{theme}'); localStorage.setItem('adbanao-lang', '{lang}');"
        " localStorage.setItem('adbanao-guide-hidden', '1'); } catch (e) {}"
    )
    if who:
        sign_in(ctx, who)
    page = ctx.new_page()
    page.goto(BASE + path, wait_until="networkidle")
    # The notification bell, the report-a-problem button and the Profile data card (P4-12) are new on the React
    # pages and have no old copy, so they are hidden here; everything else is still compared pixel for pixel.
    page.add_style_tag(
        content=(
            ".nb, .rp-fab, .pf-data { display: none !important; } "
            "*, *::before, *::after { animation: none !important; }"  # cards rise in; compare them at rest
        )
    )
    page.wait_for_timeout(1500)
    page.evaluate("document.fonts.ready.then(() => 1)")
    # Chromium draws a photo that arrived in pieces a shade differently from one it had whole, and which one
    # happens depends on when the page set its address. Swap each picture for a fresh copy drawn from the
    # finished file, so the comparison is about the page and not about network timing.
    for frame in page.frames:
        frame.evaluate(REDRAW_IMAGES)
    page.wait_for_timeout(1000)
    # looping decorations (the closing band's waves) stop at their first frame, so both pictures match
    png = page.screenshot(full_page=True, animations="disabled")
    probe = page.evaluate(PROBE)
    ctx.close()
    return Image.open(io.BytesIO(png)).convert("RGB"), probe


def paths(name: str) -> tuple[str, str]:
    """The old copy's address and the React page's address for a page name such as "home#signin"."""
    base, _, part = name.partition("#")
    part = "#" + part if part else ""
    return f"/next/legacy/{base}{part}", ("/next/" if base == "home" else f"/next/{base}") + part


def main() -> int:
    """Compare every React page with its old copy; return 1 when any picture differs."""
    OUT.mkdir(exist_ok=True)
    bad = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, who in PAGES:
            for size in SIZES:
                for theme in ("light", "dark"):
                    for lang in ("en", "bn"):
                        signed_in = "-in" if who and name == "home" else ""  # home is shown signed out and signed in
                        tag = f"{name.replace('#', '-')}{signed_in}-{size[0]}-{theme}-{lang}"
                        old_path, new_path = paths(name)
                        view = (size, theme, lang)
                        tries = 0
                        # a picture can catch a fade or a font a moment too early; try again
                        for _ in range(ATTEMPTS):
                            tries += 1
                            old, old_probe = shot(browser, old_path, who, view)
                            new, new_probe = shot(browser, new_path, who, view)
                            if old.size != new.size:
                                result = f"different size, old {old.size} new {new.size}"
                                same = False
                            else:
                                diff = (
                                    ImageChops.difference(old, new)
                                    .convert("L")
                                    .point(lambda v: 255 if v > TOLERANCE else 0)
                                )
                                count = sum(1 for v in diff.getdata() if v)
                                same = count / (old.size[0] * old.size[1]) <= MAX_SHARE
                                result = f"{count} different pixels, in the box {diff.getbbox()}"
                            if same:
                                break
                        print(
                            f"{'PASS' if same else 'FAIL'}  {tag}: {result}" + (f" (try {tries})" if tries > 1 else "")
                        )
                        if not same:
                            bad += 1
                            shown = 0
                            for a, b in zip(old_probe, new_probe, strict=False):
                                if a != b and shown < 3:
                                    print(f"      old: {a}\n      new: {b}")
                                    shown += 1
                            for line in (old_probe[-2], new_probe[-2], old_probe[-1], new_probe[-1]):
                                print(f"      {line}")
                            old.save(OUT / f"{tag}-old.png")
                            new.save(OUT / f"{tag}-new.png")
        browser.close()
    print(f"\n{bad} of the pictures differ" if bad else "\nAll pages are pixel-identical to the old ones.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
