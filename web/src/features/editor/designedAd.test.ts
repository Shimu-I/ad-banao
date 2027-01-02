/** A designed ad in the editor: its own places and colours, and its badge and contact (P5-15). */
import { describe, expect, it } from "vitest";

import { buildLayout, coloursOf, loadLayout, lookOf, startPieces, type Look } from "./model";
import { editorReducer, newEditor } from "./reducer";
import { testSpec } from "./testing/spec";

const slot = (x: number, fs?: number) => ({ x, y: 10, w: 40, h: 8, fs });
const layout = {
  photo: { x: 0, y: 0, w: 50, h: 100 },
  headline: slot(51, 5),
  price: slot(52, 4),
  button: slot(53, 2),
  badge: slot(54, 2),
  contact: slot(55, 1.5),
  tagline: slot(56, 2),
};
const spec = {
  ...testSpec,
  arrangements: [
    { key: "offer", playbook_version: 1, label: "Offer", centred: true, layouts: { fb: layout, ig: layout } },
  ],
};
const design = {
  archetype: "offer",
  playbook_version: 1,
  colors: { background: "#ffffff", surface: "#eeeeee", text: "#111111", accent: "#aa0000", on_accent: "#fefefe" },
  slots: ["photo", "headline", "price", "button", "badge", "contact"],
};
const look = lookOf(spec, design) as Look;

describe("a designed ad", () => {
  it("starts with the pieces its design shows, in the places of its arrangement", () => {
    const pieces = startPieces(spec, "fb", look);
    expect(Object.keys(pieces).sort()).toEqual([...design.slots].sort());
    expect(pieces.badge).toMatchObject({ x: 54, w: 40, fs: 2 });
    expect(startPieces(spec, "fb").headline.x).toBe(50); // an older ad
  });

  it("takes its colours from the design, not from a colour set", () => {
    expect(coloursOf(spec, { template: "cream", look })).toEqual({
      background: "#ffffff",
      text: "#111111",
      accent: "#aa0000",
      onAccent: "#fefefe",
    });
    const { background, text, accent } = testSpec.templates[1];
    expect(coloursOf(spec, { template: "cream" })).toEqual({ background, text, accent, onAccent: background });
  });

  it("saves and loads the badge and the contact like the other pieces", () => {
    const pieces = startPieces(spec, "fb", look);
    pieces.badge = { ...pieces.badge, x: 3, fill: "#123456" };
    pieces.contact.hidden = true;
    const saved = buildLayout(pieces, {}, true, null);
    expect(saved.badge).toMatchObject({ x: 3, fill: "#123456" });
    const again = startPieces(spec, "fb", look);
    loadLayout(saved, again, {});
    expect(again).toEqual(pieces);
  });

  it("keeps its arrangement in another size", () => {
    const start = newEditor(spec, "fb", "cream");
    const opened = editorReducer(start, {
      type: "open",
      design: { ...start.design, look, pieces: startPieces(spec, "fb", look) },
    });
    const next = editorReducer(opened, { type: "size", size: "ig" });
    expect(next.design.pieces.badge.x).toBe(54);
    expect(next.design.pieces.tagline).toBeUndefined();
  });

  it("falls back to the usual places when the server no longer knows the arrangement", () => {
    expect(lookOf(spec, { ...design, archetype: "gone" })).toBeUndefined();
    expect(lookOf(spec, null)).toBeUndefined();
  });
});
