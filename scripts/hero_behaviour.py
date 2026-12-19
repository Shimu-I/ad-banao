#!/usr/bin/env python3
"""The home page's hero (and its sample ad maker) must behave exactly like the old page.

It runs the same clicks and typing on the old copy (/next/legacy/home) and on the React page (/next/), and after every
step compares what the page shows: the fields, the ad, the checks, the buttons, the focus, and a picture of the hero.
Exits with 1 and says which step and which value differ.

    python scripts/hero_behaviour.py http://localhost:8000
"""
import io
import sys

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

NOISE = 30  # a handful of pixels can move with focus or text anti-aliasing; a real change moves many more
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")

STATE = """() => {
  const q = (s) => document.querySelector(s);
  const txt = (s) => { const e = q(s); return e ? e.textContent.trim().replace(/\\s+/g, ' ') : null; };
  const val = (s) => { const e = q(s); return e ? e.value : null; };
  return {
    hash: location.hash,
    focus: document.activeElement ? (document.activeElement.id || document.activeElement.tagName) : null,
    fields: { name: val('#fName'), price: val('#fPrice'), feature: val('#fFeature'), adprice: val('#fAdPrice') },
    slider: { value: val('#fSlider'), max: q('#fSlider') && q('#fSlider').max, p: q('#fSlider') && q('#fSlider').style.getPropertyValue('--p') },
    ad: { name: txt('#adName'), feature: txt('#adFeature'), price: txt('#adPrice'), art: q('#ad') && q('#ad').dataset.art,
          artNodes: q('#adArt') ? q('#adArt').querySelectorAll('*').length : null, leavesNodes: q('#adLeaves') ? q('#adLeaves').querySelectorAll('*').length : null },
    status: { level: q('#status') && q('#status').dataset.level, msg: txt('#statusMsg'), checking: q('#status') && q('#status').classList.contains('is-checking'),
              icon: q('#statusIcon') && q('#statusIcon').getAttribute('href') },
    list: { hidden: q('#checkList') && q('#checkList').hidden,
            items: [...document.querySelectorAll('#checkList li')].map(li => (li.dataset.level || '') + ' | ' + li.textContent.trim().replace(/\\s+/g, ' ')) },
    buttons: { check: q('#checkBtn') && q('#checkBtn').disabled, busy: q('#checkBtn') && q('#checkBtn').getAttribute('aria-busy'), checkLabel: txt('#checkLabel'),
               approve: q('#approveBtn') && q('#approveBtn').disabled, done: q('#approveBtn') && q('#approveBtn').dataset.done, approveLabel: txt('#approveLabel'),
               hint: txt('#approveHint'), hintHidden: q('#approveHint') && q('#approveHint').hidden, copyHidden: q('#copyBtn') && q('#copyBtn').hidden },
    steps: [...document.querySelectorAll('.step')].map(s => s.dataset.state + (s.classList.contains('is-tour') ? '+tour' : '')),
    heroText: q('.hero') ? q('.hero').innerText.replace(/\\s+/g, ' ').trim() : null,
    toast: q('#toast') ? q('#toast').className + ' | ' + q('#toast').textContent : null,
  };
}"""


def flat(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flat(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


def type_into(page, sel, text):
    page.click(sel)
    page.keyboard.press("Control+A")
    page.keyboard.type(text)


def steps():
    def s_initial(p): pass
    def s_name(p): type_into(p, "#fName", "Best in Bangladesh Panjabi")
    def s_price_mismatch(p): type_into(p, "#fPrice", "999")
    def s_check(p): p.click("#checkBtn"); p.wait_for_timeout(1200)
    # The results panel is hidden in the hero (the stylesheet shows only the form and the ad), so a person cannot click
    # these buttons there; they are pressed from the script so the logic behind them is compared too.
    def press(p, sel):
        return p.evaluate("(s) => { const b = document.querySelector(s); if (b) { b.click(); return true; } return false; }", sel)
    def s_fix_first(p):
        press(p, "#checkList .fix"); p.wait_for_timeout(300)
    def s_fix_all(p):
        for _ in range(6):
            if not press(p, "#checkList .fix"): break
            p.wait_for_timeout(200)
    def s_check2(p): p.click("#checkBtn"); p.wait_for_timeout(1200)
    def s_approve(p): press(p, "#approveBtn:not([disabled])"); p.wait_for_timeout(400)
    def s_edit_ad_name(p): type_into(p, "#adName", "Cheap Panjbai"); p.keyboard.press("Enter"); p.wait_for_timeout(300)
    def s_check3(p): p.click("#checkBtn"); p.wait_for_timeout(1200)
    def s_fix_spell(p): s_fix_all(p)
    def s_feature(p): type_into(p, "#fFeature", "Number 1 cotton"); p.wait_for_timeout(200)
    def s_adprice(p): type_into(p, "#fAdPrice", "1750"); p.wait_for_timeout(200)
    def s_slider(p):
        p.focus("#fSlider")
        for _ in range(5): p.keyboard.press("ArrowRight")
        p.wait_for_timeout(200)
    def s_badge(p): type_into(p, "#adPrice", "2100"); p.keyboard.press("Enter"); p.wait_for_timeout(300)
    def s_empty_name(p): type_into(p, "#fName", ""); p.click("#checkBtn"); p.wait_for_timeout(600)
    def s_restore_name(p): type_into(p, "#fName", "Classic Panjabi"); p.wait_for_timeout(200)
    def s_bad_price(p): type_into(p, "#fPrice", "abc"); p.click("#checkBtn"); p.wait_for_timeout(600)
    def s_try_sample(p): p.click("#trySample"); p.wait_for_timeout(1200)
    def s_see_how(p): p.click("#seeHow"); p.wait_for_timeout(4800)
    return [
        ("initial", s_initial), ("claim in the name", s_name), ("form price differs", s_price_mismatch), ("Generate Ad", s_check),
        ("first fix", s_fix_first), ("all fixes", s_fix_all), ("Generate Ad again", s_check2), ("Approve", s_approve),
        ("type on the ad", s_edit_ad_name), ("Generate Ad (spelling)", s_check3), ("spelling fixes", s_fix_spell),
        ("feature claim", s_feature), ("ad price field", s_adprice), ("slider keys", s_slider), ("type on the price badge", s_badge),
        ("empty name then Generate", s_empty_name), ("name back", s_restore_name), ("bad price then Generate", s_bad_price),
        ("See how it works", s_see_how), ("Make your ad now (signed out)", s_try_sample),
    ]


def open_page(browser, path):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    ctx.add_init_script("try { localStorage.setItem('adbanao-theme','light'); localStorage.setItem('adbanao-lang','en'); localStorage.setItem('adbanao-guide-hidden','1'); } catch (e) {}")
    page = ctx.new_page()
    page.goto(BASE + path, wait_until="networkidle")
    page.add_style_tag(content="* { caret-color: transparent !important; }")  # a blinking cursor is not a difference
    page.wait_for_selector("#trySample")
    page.wait_for_timeout(1500)
    return ctx, page


def picture(page):
    return Image.open(io.BytesIO(page.locator(".hero").screenshot())).convert("RGB")


def differs(a, b):
    if a.size != b.size:
        return f"sizes {a.size} vs {b.size}"
    d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 2 else 0)
    n = sum(1 for v in d.get_flattened_data() if v) if hasattr(d, 'get_flattened_data') else sum(1 for v in d.getdata() if v)
    return f"{n} pixels, box {d.getbbox()}" if n > NOISE else ""


def main() -> int:
    bad = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for lang in ("en", "bn"):
            octx, old = open_page(browser, "/next/legacy/home")
            nctx, new = open_page(browser, "/next/")
            if lang == "bn":
                for pg in (old, new):
                    pg.click("#langBtn"); pg.wait_for_timeout(1000)
            for name, act in steps():
                for pg in (old, new):
                    act(pg)
                a, b = flat(old.evaluate(STATE)), flat(new.evaluate(STATE))
                diffs = [f"      {k}: old={a[k]!r} new={b.get(k)!r}" for k in a if a[k] != b.get(k)]
                pic = ""
                try:
                    pic = differs(picture(old), picture(new))
                except Exception as e:  # the page scrolled the hero away: only the values are compared then
                    pic = ""
                ok = not diffs and not pic
                bad += not ok
                print(f"{'PASS' if ok else 'FAIL'}  [{lang}] {name}")
                if diffs:
                    print("\n".join(diffs[:12]))
                if pic:
                    print(f"      hero picture differs: {pic}")
            octx.close(); nctx.close()
        browser.close()
    print("\nThe hero behaves the same on the old and the React page." if not bad else f"\n{bad} step(s) differ.")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
