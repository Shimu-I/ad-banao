import { describe, expect, it } from "vitest";

import { testSpec } from "./testing/spec";
import { buildLayout, computeChecks, digits, findClaim, loadLayout, startPieces, stripClaims } from "./model";

describe("the ad editor's model", () => {
  it("a saved layout comes back as the same pieces", () => {
    const els = startPieces(testSpec, "ig");
    els.headline.x = 12.5;
    els.price.fill = "#ff0000";
    els.tagline.hidden = true;
    els.photo.zoom = 1.6;
    els.photo.fx = 30;
    els.ex_abc = { x: 10, y: 88, w: 40, fs: 2.6, color: "#123456" };
    const txt = { headline: "H", tagline: "T", button: "B", desc: "D", ex_abc: " Extra " };
    const layout = buildLayout(els, txt, false, "#abcdef");
    expect(layout.extras).toEqual([{ id: "abc", text: "Extra", x: 10, y: 88, w: 40, fs: 2.6, color: "#123456" }]);

    const back = startPieces(testSpec, "ig");
    const backTxt = { headline: "H", tagline: "T", button: "B", desc: "D" } as Record<string, string>;
    expect(loadLayout(layout, back, backTxt)).toEqual({ panelOn: false, bgColor: "#abcdef" });
    expect(back.headline.x).toBe(12.5);
    expect(back.price.fill).toBe("#ff0000");
    expect(back.tagline.hidden).toBe(true);
    expect(back.photo).toMatchObject({ zoom: 1.6, fx: 30 });
    expect(back.ex_abc).toMatchObject({ x: 10, y: 88, w: 40, fs: 2.6 });
    expect(backTxt.ex_abc).toBe("Extra");
  });

  it("[REG-045] a hidden added text is saved with its place and words, and comes back hidden", () => {
    const els = startPieces(testSpec, "fb");
    els.ex_a = { x: 12, y: 34, w: 40, fs: 2, color: "#123456", hidden: true };
    const layout = buildLayout(els, { ex_a: "Free delivery" }, true, null);
    expect(layout.extras).toEqual([
      { id: "a", text: "Free delivery", x: 12, y: 34, w: 40, fs: 2, color: "#123456", hidden: true },
    ]);

    const back = startPieces(testSpec, "fb");
    const words: Record<string, string> = {};
    loadLayout(layout, back, words);
    expect(back.ex_a).toEqual(els.ex_a);
    expect(words.ex_a).toBe("Free delivery");
  });

  it("empty extra texts are not saved, shown or hidden", () => {
    const els = startPieces(testSpec, "fb");
    els.ex_a = { x: 1, y: 1, w: 40, fs: 2, hidden: true };
    els.ex_b = { x: 1, y: 1, w: 40, fs: 2 };
    const layout = buildLayout(
      els,
      { headline: "", tagline: "", button: "", desc: "", ex_a: " ", ex_b: "  " },
      true,
      null,
    );
    expect(layout.extras).toEqual([]);
    expect(layout).not.toHaveProperty("bg_color");
  });

  it("risky claims are found unless allowed, and Fix it takes them out", () => {
    const txt = { headline: "Best in Bangladesh: pure oil", tagline: "Fresh", button: "Buy", desc: "" };
    expect(findClaim(txt, [])).toBe("best in bangladesh");
    expect(findClaim(txt, ["Best in Bangladesh"])).toBeUndefined();
    expect(computeChecks(txt, [])[0]).toMatchObject({ s: "attn", fix: true });
    expect(stripClaims(txt).headline).toBe("Pure oil");
  });

  it("Bangla ads show Bangla digits", () => {
    expect(digits("285", "bn")).toBe("২৮৫");
    expect(digits("285", "en")).toBe("285");
  });
});
