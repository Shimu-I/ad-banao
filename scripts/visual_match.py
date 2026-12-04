"""Pixel comparison of the old home page (frontend/index.html) and the React home page (web/dist, at /next/).

Serves both from one address, opens each in Chromium at several widths and in light and dark,
takes full-page screenshots and counts the pixels that differ. Exits with 1 when they do not match.
Pictures are written to visual-out/ so a person can look at them (old, new, and a red difference map).

Run after `npm run build` in web/:   python scripts/visual_match.py
Needs: playwright with chromium, Pillow, and internet (fonts and the old page's Tailwind script).
"""
from __future__ import annotations

import functools
import http.server
import sys
import threading
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OLD_DIR = ROOT / "frontend"
NEW_DIR = ROOT / "web" / "dist"
OUT = ROOT / "visual-out"
VIEWS = [(1440, 900, "light"), (1440, 900, "dark"), (768, 1024, "light"), (390, 844, "light")]
PIXEL_TOLERANCE = 8      # per-channel difference that counts as "different" (hides anti-aliasing noise)
MAX_DIFFERENT_SHARE = 0.0005  # at most 0.05% of the pixels may differ


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):  # keep the log short
        pass

    def translate_path(self, path: str) -> str:
        path = path.split("?", 1)[0].split("#", 1)[0]
        if path == "/next" or path.startswith("/next/"):
            rel = path[len("/next"):].lstrip("/")
            target = NEW_DIR / rel
            return str(target if target.is_file() else NEW_DIR / "index.html")
        return str(OLD_DIR / path.lstrip("/"))


def shoot(browser, url: str, width: int, height: int, theme: str, out: Path) -> None:
    ctx = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce", color_scheme="light")
    page = ctx.new_page()
    page.add_init_script("try{localStorage.setItem('adbanao-theme','%s')}catch(e){}" % theme)
    page.goto(url, wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(1500)
    page.screenshot(path=str(out), full_page=True)
    ctx.close()


def compare(old_png: Path, new_png: Path, diff_png: Path) -> tuple[bool, str]:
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
    return share <= MAX_DIFFERENT_SHARE, note


def main() -> int:
    if not (NEW_DIR / "index.html").is_file():
        print("web/dist is missing. Run `npm run build` in web/ first.")
        return 2
    OUT.mkdir(exist_ok=True)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler))
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    failed = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width, height, theme in VIEWS:
            tag = f"{width}-{theme}"
            old_png, new_png, diff_png = OUT / f"old-{tag}.png", OUT / f"new-{tag}.png", OUT / f"diff-{tag}.png"
            shoot(browser, f"{base}/index.html", width, height, theme, old_png)
            shoot(browser, f"{base}/next/", width, height, theme, new_png)
            ok, note = compare(old_png, new_png, diff_png)
            print(("MATCH  " if ok else "DIFFERS"), tag, "-", note)
            failed += 0 if ok else 1
        browser.close()
    server.shutdown()
    print("All views match." if not failed else f"{failed} view(s) differ. Pictures are in visual-out/.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
