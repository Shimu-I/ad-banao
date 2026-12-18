"""Pixel comparison of the old home page (frontend/index.html) and the React home page (web/dist, at /next/).

Serves both from one address, opens each in headless Chrome (Selenium) at several widths and in light and dark,
takes full-page screenshots and counts the pixels that differ. Exits with 1 when they do not match.
Pictures are written to visual-out/ so a person can look at them (old, new, and a red difference map).

Run after `npm run build` in web/:   python scripts/visual_match.py
Needs: selenium with Chrome (Selenium Manager fetches the driver), Pillow, and internet (fonts and the old page's
Tailwind script).
"""

from __future__ import annotations

import base64
import functools
import http.server
import io
import sys
import threading
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait

ROOT = Path(__file__).resolve().parent.parent
OLD_DIR = ROOT / "frontend"
NEW_DIR = ROOT / "web" / "dist"
OUT = ROOT / "visual-out"
VIEWS = [(1440, 900, "light"), (1440, 900, "dark"), (768, 1024, "light"), (390, 844, "light")]
PIXEL_TOLERANCE = 8  # per-channel difference that counts as "different" (hides anti-aliasing noise)
MAX_DIFFERENT_SHARE = 0.0005  # at most 0.05% of the pixels may differ
ATTEMPTS = 3


class Handler(http.server.SimpleHTTPRequestHandler):
    """Serves the old frontend at / and the new build at /next (single-page fallback to its index.html)."""

    def log_message(self, format: str, *args: object) -> None:
        """Keep the log short: print nothing per request."""

    def translate_path(self, path: str) -> str:
        """Map a URL path to the old or new build folder."""
        path = path.split("?", 1)[0].split("#", 1)[0]
        if path == "/next" or path.startswith("/next/"):
            rel = path[len("/next") :].lstrip("/")
            target = NEW_DIR / rel
            return str(target if target.is_file() else NEW_DIR / "index.html")
        return str(OLD_DIR / path.lstrip("/"))


PROBE = """return (() => {
  const all = Array.from(getComputedStyle(document.body)).filter(k => !k.startsWith('--'));
  const props = ['display','position','fontSize','lineHeight','fontFamily','fontWeight','marginTop','marginBottom',
                 'paddingTop','paddingBottom','borderTopWidth','borderBottomWidth','borderTopColor','height','width','listStyleType','verticalAlign','cursor','color'];
  return Array.from(document.querySelectorAll('header *, main *, footer *'))
    .filter(e => !e.closest('svg') || e.tagName === 'svg').map((e, i) => {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    const st = {}; (e.closest('header') ? all : props).forEach(k => { st[k] = cs[k] || cs.getPropertyValue(k); });
    const tag = e.tagName.toLowerCase() + (e.id ? '#' + e.id : '')
      + (e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : '');
    return { i, tag, top: Math.round((r.top + scrollY) * 10) / 10,
             h: Math.round(r.height * 10) / 10, w: Math.round(r.width * 10) / 10, st };
  });
})();"""
SETTLED = "const done = arguments[arguments.length - 1]; document.fonts.ready.then(() => done(true));"


def open_page(url: str, width: int, height: int, theme: str) -> webdriver.Chrome:
    """A fresh headless Chrome showing the page at this viewport, with reduced motion, light colours and the theme."""
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--hide-scrollbars")
    driver = webdriver.Chrome(options=options)
    driver.set_script_timeout(30)
    driver.execute_cdp_cmd(
        "Emulation.setDeviceMetricsOverride",
        {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False},
    )
    media = [{"name": "prefers-reduced-motion", "value": "reduce"}, {"name": "prefers-color-scheme", "value": "light"}]
    driver.execute_cdp_cmd("Emulation.setEmulatedMedia", {"features": media})
    theme_script = f"try{{localStorage.setItem('adbanao-theme','{theme}')}}catch(e){{}}"
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": theme_script})
    driver.get(url)
    WebDriverWait(driver, 30).until(lambda d: d.execute_script("return document.readyState") == "complete")
    driver.execute_async_script(SETTLED)
    return driver


def probe(url: str, width: int, theme: str) -> list[dict[str, Any]]:
    """Every element's box and computed style, to explain a difference."""
    driver = open_page(url, width, 900, theme)
    try:
        time.sleep(1)  # late layout shifts (web fonts swapping in) settle; a tool's pause, not a test wait
        return list(driver.execute_script(PROBE))
    finally:
        driver.quit()


def explain(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> None:
    """Print the first elements whose size or style differs, to show what to fix."""
    if len(old) != len(new):
        print(f"    element count differs: old {len(old)}, new {len(new)}")
    shown = 0
    for a, b in zip(old, new, strict=False):
        if a["tag"] != b["tag"]:
            print(f"    structure differs at element {a['i']}: old {a['tag']} / new {b['tag']}")
            return
        styles = {
            k: (a["st"][k], b["st"].get(k))
            for k in a["st"]
            if a["st"][k] != b["st"].get(k) and k not in ("height", "width")
        }
        if abs(a["h"] - b["h"]) > 0.5 or abs(a["w"] - b["w"]) > 0.5 or styles:
            styles = {k: v for k, v in list(styles.items())[:10]}
            size = f"size old {a['w']}x{a['h']} new {b['w']}x{b['h']}"
            print(f"    {a['tag']} at y={a['top']}: {size}; style differences: {styles}")
            shown += 1
            if shown >= 8:
                return


def shoot(url: str, width: int, height: int, theme: str, out: Path) -> None:
    """A full-page screenshot of the page."""
    driver = open_page(url, width, height, theme)
    try:
        # The footer waves drift slowly even for reduced-motion, so hold them still for the picture.
        driver.execute_script(
            "const s = document.createElement('style');"
            "s.textContent = '.cta-ground .wv{animation:none!important;transform:none!important}';"
            "document.head.appendChild(s);"
        )
        time.sleep(1.5)  # images and fonts finish painting; a tool's pause, not a test wait
        size = driver.execute_cdp_cmd("Page.getLayoutMetrics", {})["cssContentSize"]
        clip = {"x": 0, "y": 0, "width": width, "height": size["height"], "scale": 1}
        shot = driver.execute_cdp_cmd(
            "Page.captureScreenshot", {"format": "png", "captureBeyondViewport": True, "clip": clip}
        )
        out.write_bytes(base64.b64decode(shot["data"]))
    finally:
        driver.quit()


def compare(old_png: Path, new_png: Path, diff_png: Path) -> tuple[bool, str]:
    """Whether two screenshots match within the tolerance; writes diff_png and returns a short note."""
    a = Image.open(old_png).convert("RGB")
    b = Image.open(new_png).convert("RGB")
    if a.size != b.size:
        return False, f"page size differs: old {a.size[0]}x{a.size[1]}, new {b.size[0]}x{b.size[1]}"
    mask = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > PIXEL_TOLERANCE else 0)
    total = a.size[0] * a.size[1]
    different = mask.histogram()[255]
    share = different / total
    red = Image.new("RGB", a.size, (255, 0, 0))
    Image.composite(red, a.point(lambda v: v // 2 + 100), mask).save(diff_png)
    note = f"{different} of {total} pixels differ ({share:.4%})"
    if different:
        box = mask.getbbox()
        note += f", inside x {box[0]}-{box[2]}, y {box[1]}-{box[3]}"
        # Which 200px-tall bands of the page hold the differences
        bands = []
        for y in range(0, a.size[1], 200):
            n = mask.crop((0, y, a.size[0], min(y + 200, a.size[1]))).histogram()[255]
            if n:
                bands.append((n, y))
        bands.sort(reverse=True)
        note += "; most in bands starting at y=" + ", ".join(f"{y} ({n}px)" for n, y in bands[:6])
        # Which 40px-wide columns of the top band hold the differences
        top = bands[0][1] if bands else 0
        cols = []
        for x in range(0, a.size[0], 40):
            n = mask.crop((x, top, min(x + 40, a.size[0]), min(top + 200, a.size[1]))).histogram()[255]
            if n:
                cols.append((n, x))
        cols.sort(reverse=True)
        note += "; in that band, columns x=" + ", ".join(f"{x} ({n}px)" for n, x in cols[:6])
    if different and different < 3000:
        # Print the differing area of both pages as small pictures (base64 PNG) so it can be looked at from the log.
        box = mask.getbbox()
        pad = 6
        box = (max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, a.size[0]), min(box[3] + pad, a.size[1]))
        for label, im in (("old", a), ("new", b)):
            crop = im.crop(box)
            crop = crop.resize((crop.size[0] * 4, crop.size[1] * 4), Image.NEAREST)
            buf = io.BytesIO()
            crop.save(buf, "PNG")
            print(f"CROP {diff_png.stem} {label} {box} " + base64.b64encode(buf.getvalue()).decode())
    return share <= MAX_DIFFERENT_SHARE, note


def main() -> int:
    """Screenshot both versions in every view and compare them; 0 when all match, 1 otherwise, 2 if not built."""
    if not (NEW_DIR / "index.html").is_file():
        print("web/dist is missing. Run `npm run build` in web/ first.")
        return 2
    OUT.mkdir(exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler))
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    failed = 0
    for width, height, theme in VIEWS:
        tag = f"{width}-{theme}"
        old_png, new_png, diff_png = OUT / f"old-{tag}.png", OUT / f"new-{tag}.png", OUT / f"diff-{tag}.png"
        # Web fonts can finish loading at slightly different moments, so a view gets up to three
        # tries. It passes when any try matches; a real difference fails every time.
        for attempt in range(1, ATTEMPTS + 1):
            shoot(f"{base}/index.html", width, height, theme, old_png)
            shoot(f"{base}/next/", width, height, theme, new_png)
            ok, note = compare(old_png, new_png, diff_png)
            if ok:
                break
            print(f"  try {attempt} of {ATTEMPTS} differs for {tag}: {note[:160]}")
        print(("MATCH  " if ok else "DIFFERS"), tag, "-", note)
        if "differ" in note and not note.startswith("0 of"):
            explain(probe(f"{base}/index.html", width, theme), probe(f"{base}/next/", width, theme))
        failed += 0 if ok else 1
    server.shutdown()
    print("All views match." if not failed else f"{failed} view(s) differ. Pictures are in visual-out/.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
