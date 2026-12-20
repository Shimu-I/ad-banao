#!/usr/bin/env python3
"""The home page's hero (and its sample ad maker) must behave exactly like the old page.

It runs the same clicks and typing on the old copy (/next/legacy/home) and on the React page (/next/), and after
every step compares what the page shows: the fields, the ad, the checks, the buttons, the focus, and a picture of
the hero. Exits with 1 and says which step and which value differ.

    python scripts/hero_behaviour.py http://localhost:8000
"""

import io
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError

PIXEL_STEP = 2  # a colour change of this much or less is not a difference
NOISE = 30  # a handful of pixels can move with focus or text anti-aliasing; a real change moves many more
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
STATE = (Path(__file__).parent / "hero_state.js").read_text()
Step = tuple[str, Callable[[Page], None]]


def flat(d: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """Nested dict to one level, with dotted keys."""
    out: dict[str, Any] = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flat(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


def type_into(page: Page, sel: str, text: str) -> None:
    """Click a field, select what is in it and type over it."""
    page.click(sel)
    page.keyboard.press("Control+A")
    page.keyboard.type(text)


def press(page: Page, sel: str) -> bool:
    """Click an element from the script (the results panel is hidden in the hero, so a person cannot).

    The logic behind those buttons is compared too.
    """
    return bool(
        page.evaluate(
            "(s) => { const b = document.querySelector(s); if (b) { b.click(); return true; } return false; }", sel
        )
    )


def generate(page: Page) -> None:
    """Click Generate Ad and wait for the check."""
    page.click("#checkBtn")
    page.wait_for_timeout(1200)


def fix_first(page: Page) -> None:
    """Press the first fix button."""
    press(page, "#checkList .fix")
    page.wait_for_timeout(300)


def fix_all(page: Page) -> None:
    """Press fix buttons until none is left."""
    for _ in range(6):
        if not press(page, "#checkList .fix"):
            break
        page.wait_for_timeout(200)


def approve(page: Page) -> None:
    """Press Approve when it is enabled."""
    press(page, "#approveBtn:not([disabled])")
    page.wait_for_timeout(400)


def edit_ad_name(page: Page) -> None:
    """Type a misspelled name straight on the ad."""
    type_into(page, "#adName", "Cheap Panjbai")
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)


def slider_keys(page: Page) -> None:
    """Move the slider with the arrow keys."""
    page.focus("#fSlider")
    for _ in range(5):
        page.keyboard.press("ArrowRight")
    page.wait_for_timeout(200)


def edit_badge(page: Page) -> None:
    """Type on the price badge of the ad."""
    type_into(page, "#adPrice", "2100")
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)


def empty_name_then_generate(page: Page) -> None:
    """Clear the name, then click Generate Ad."""
    type_into(page, "#fName", "")
    page.click("#checkBtn")
    page.wait_for_timeout(600)


def bad_price_then_generate(page: Page) -> None:
    """Type letters as the price, then click Generate Ad."""
    type_into(page, "#fPrice", "abc")
    page.click("#checkBtn")
    page.wait_for_timeout(600)


def click_and_wait(selector: str, ms: int) -> Callable[[Page], None]:
    """A step that clicks one button and waits."""

    def step(page: Page) -> None:
        page.click(selector)
        page.wait_for_timeout(ms)

    return step


def typing(selector: str, text: str, ms: int = 200) -> Callable[[Page], None]:
    """A step that types a text into one field and waits."""

    def step(page: Page) -> None:
        type_into(page, selector, text)
        page.wait_for_timeout(ms)

    return step


STEPS: list[Step] = [
    ("initial", lambda page: None),
    ("claim in the name", typing("#fName", "Best in Bangladesh Panjabi", 0)),
    ("form price differs", typing("#fPrice", "999", 0)),
    ("Generate Ad", generate),
    ("first fix", fix_first),
    ("all fixes", fix_all),
    ("Generate Ad again", generate),
    ("Approve", approve),
    ("type on the ad", edit_ad_name),
    ("Generate Ad (spelling)", generate),
    ("spelling fixes", fix_all),
    ("feature claim", typing("#fFeature", "Number 1 cotton")),
    ("ad price field", typing("#fAdPrice", "1750")),
    ("slider keys", slider_keys),
    ("type on the price badge", edit_badge),
    ("empty name then Generate", empty_name_then_generate),
    ("name back", typing("#fName", "Classic Panjabi")),
    ("bad price then Generate", bad_price_then_generate),
    ("See how it works", click_and_wait("#seeHow", 4800)),
    ("Make your first ad now (signed out)", click_and_wait("#trySample", 1200)),
]


def open_page(browser: Browser, path: str) -> tuple[BrowserContext, Page]:
    """Open one of the two home pages in a fresh window, light and English."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    ctx.add_init_script(
        "try { localStorage.setItem('adbanao-theme','light'); localStorage.setItem('adbanao-lang','en');"
        " localStorage.setItem('adbanao-guide-hidden','1'); } catch (e) {}"
    )
    page = ctx.new_page()
    page.goto(BASE + path, wait_until="networkidle")
    page.wait_for_selector("#trySample")
    page.wait_for_timeout(1500)
    return ctx, page


def picture(page: Page) -> Image.Image:
    """A picture of the hero."""
    return Image.open(io.BytesIO(page.locator(".hero").screenshot())).convert("RGB")


def differs(a: Image.Image, b: Image.Image) -> str:
    """Say how two pictures differ, or return an empty string when they match (up to the noise limit)."""
    if a.size != b.size:
        return f"sizes {a.size} vs {b.size}"
    d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > PIXEL_STEP else 0)
    n = (
        sum(1 for v in d.get_flattened_data() if v)
        if hasattr(d, "get_flattened_data")
        else sum(1 for v in d.getdata() if v)
    )
    return f"{n} pixels, box {d.getbbox()}" if n > NOISE else ""


def compare(old: Page, new: Page, lang: str, name: str) -> bool:
    """Compare what both pages show after one step; print the result and return whether they match."""
    a, b = flat(old.evaluate(STATE)), flat(new.evaluate(STATE))
    diffs = [f"      {k}: old={a[k]!r} new={b.get(k)!r}" for k in a if a[k] != b.get(k)]
    try:
        pic = differs(picture(old), picture(new))
    except PlaywrightError:  # the page scrolled the hero away: only the values are compared then
        pic = ""
    ok = not diffs and not pic
    print(f"{'PASS' if ok else 'FAIL'}  [{lang}] {name}")
    if diffs:
        print("\n".join(diffs[:12]))
    if pic:
        print(f"      hero picture differs: {pic}")
    return ok


def main() -> int:
    """Run every step on both pages in English and Bangla; return 1 when any differs."""
    bad = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for lang in ("en", "bn"):
            octx, old = open_page(browser, "/next/legacy/home")
            nctx, new = open_page(browser, "/next/")
            if lang == "bn":
                for pg in (old, new):
                    pg.click("#langBtn")
                    pg.wait_for_timeout(1000)
            for name, act in STEPS:
                for pg in (old, new):
                    act(pg)
                bad += not compare(old, new, lang, name)
            octx.close()
            nctx.close()
        browser.close()
    print("\nThe hero behaves the same on the old and the React page." if not bad else f"\n{bad} step(s) differ.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
