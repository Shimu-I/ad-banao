import { describe, expect, it } from "vitest";

import { canRedo, canUndo, editorReducer, MAX_UNDO, newEditor, type EditorAction, type EditorState } from "./reducer";
import { testSpec } from "./testing/spec";

const run = (state: EditorState, ...actions: EditorAction[]) => actions.reduce(editorReducer, state);
const start = () => newEditor(testSpec, "fb", "cream");
const at = (state: EditorState, piece: string) => state.design.pieces[piece];

describe("the editor's reducer", () => {
  it("[UT-WEB-001] moves, resizes, goes back twice and forward once", () => {
    const first = start();
    const moved = run(first, { type: "move", piece: "headline", x: 60, y: 30 });
    const resized = run(moved, {
      type: "resize",
      piece: "headline",
      corner: "br",
      from: at(moved, "headline"),
      box: { w: 40, h: 10 },
      dx: 20,
      dy: 0,
    });
    expect(at(resized, "headline")).toMatchObject({ x: 60, y: 30, w: 69, fs: 6 });
    expect(resized.steps).toHaveLength(3);

    const back = run(resized, { type: "undo" }, { type: "undo" });
    expect(back.design).toEqual(first.design);
    expect(back.steps).toHaveLength(3); // going back forgets nothing

    const forward = run(back, { type: "redo" });
    expect(forward.design).toEqual(moved.design);

    const other = run(forward, { type: "move", piece: "price", x: 1, y: 1 });
    expect(other.steps).toHaveLength(3); // a new change replaces the steps ahead
    expect(run(other, { type: "redo" })).toBe(other);
  });

  it("[UT-WEB-024] keeps the last 50 steps", () => {
    let state = start();
    for (let i = 1; i <= MAX_UNDO + 5; i++) state = run(state, { type: "move", piece: "price", x: i, y: 0 });
    for (let i = 0; i < MAX_UNDO + 5; i++) state = run(state, { type: "undo" });
    expect(MAX_UNDO).toBe(50);
    expect(state.steps).toHaveLength(MAX_UNDO + 1);
    expect(at(state, "price").x).toBe(5);
  });

  it("[UT-WEB-024] makes one step of a change made in many small parts", () => {
    const dragged = run(
      start(),
      { type: "move", piece: "price", x: 51, y: 70, live: true },
      { type: "move", piece: "price", x: 55, y: 71, live: true },
    );
    expect(dragged.steps).toHaveLength(1);
    const settled = run(dragged, { type: "settle" });
    expect(settled.steps).toHaveLength(2);
    expect(run(settled, { type: "settle" })).toBe(settled);
    expect(run(dragged, { type: "undo" }).design).toEqual(start().design);
    expect(run(dragged, { type: "template", template: "sage" }).steps).toHaveLength(3); // the drag is its own step
    expect(run(dragged, { type: "cancel" }).design).toEqual(start().design);
  });

  it("[UT-WEB-024] knows whether there is a way back or forward", () => {
    const first = start();
    expect([canUndo(first), canRedo(first)]).toEqual([false, false]);
    const live = run(first, { type: "move", piece: "price", x: 1, y: 1, live: true });
    expect(canUndo(live)).toBe(true);
    const back = run(live, { type: "undo" });
    expect([canUndo(back), canRedo(back)]).toEqual([false, true]);
    expect(run(first, { type: "cancel" })).toBe(first);
    expect(run(first, { type: "select", piece: null })).toBe(first);
  });

  it("[UT-WEB-024] cannot resize words whose size on the screen is not known", () => {
    const state = start();
    const from = at(state, "price");
    expect(run(state, { type: "resize", piece: "price", corner: "br", from, dx: 5, dy: 5 })).toBe(state);
  });

  it("[UT-WEB-024] does not make a step when nothing changed", () => {
    const state = start();
    expect(run(state, { type: "move", piece: "price", x: 50, y: 70 }).steps).toHaveLength(1);
    expect(run(state, { type: "undo" })).toBe(state);
    expect(run(state, { type: "move", piece: "nothing", x: 1, y: 1 })).toBe(state);
  });

  it("[UT-WEB-024] keeps a moved piece on the ad", () => {
    const state = run(start(), { type: "move", piece: "price", x: -4, y: 300 });
    expect(at(state, "price")).toMatchObject({ x: 0, y: testSpec.limits.max_position });
    expect(at(run(state, { type: "nudge", piece: "price", dx: 10, dy: -1 }), "price")).toMatchObject({ x: 10, y: 94 });
  });

  it("[UT-WEB-024] keeps the whole photo on the ad when it is moved", () => {
    const state = run(start(), { type: "move", piece: "photo", x: 90, y: 20 });
    expect(at(state, "photo")).toMatchObject({ x: 56, y: 0, w: 44, h: 100 });
  });

  it("[UT-WEB-024] takes a photo without a size for one that fills the ad", () => {
    const pieces = { ...start().design.pieces, photo: { x: 0, y: 0 } };
    const state = run(start(), { type: "open", design: { ...start().design, pieces } });
    expect(at(run(state, { type: "move", piece: "photo", x: 5, y: 5 }), "photo")).toMatchObject({ x: 0, y: 0 });
    expect(at(run(state, { type: "photo", focus: { fx: 10 } }), "photo")).toMatchObject({ w: 100, h: 100, fx: 10 });
  });

  it("[UT-WEB-024] resizes from each corner, and keeps the opposite one in its place", () => {
    const from = { x: 20, y: 20, w: 40, h: 40 };
    const photo = (corner: "tl" | "tr" | "bl" | "br", dx: number, dy: number) =>
      at(run(start(), { type: "resize", piece: "photo", corner, from, dx, dy }), "photo");
    expect(photo("br", 10, 5)).toMatchObject({ x: 20, y: 20, w: 50, h: 45 });
    expect(photo("tl", 10, 5)).toMatchObject({ x: 30, y: 25, w: 30, h: 35 });
    expect(photo("tr", 100, -100)).toMatchObject({ x: 20, y: 0, w: 80, h: 60 });
    expect(photo("bl", 100, -100)).toMatchObject({ x: 55, y: 20, w: 5, h: 5 });

    const words = at(
      run(start(), {
        type: "resize",
        piece: "price",
        corner: "tl",
        from: { x: 50, y: 70, w: null, fs: 3 },
        box: { w: 20, h: 10 },
        dx: -10,
        dy: 0,
      }),
      "price",
    );
    expect(words).toMatchObject({ x: 40, y: 65, w: null, fs: 4.5 });
  });

  it("[UT-WEB-024] keeps the letters inside the sizes the server draws", () => {
    const size = (value: number) => at(run(start(), { type: "fontSize", piece: "headline", value }), "headline").fs;
    expect([size(0), size(5), size(99)]).toEqual([1, 5, 12]);
  });

  it("[UT-WEB-024] changes words and colours, and goes back to the standard colours", () => {
    const state = run(
      start(),
      { type: "text", piece: "headline", value: "Pure oil" },
      { type: "colour", piece: "price", part: "color", value: "#111111" },
      { type: "colour", piece: "price", part: "fill", value: "#222222" },
    );
    expect(state.design.words.headline).toBe("Pure oil");
    expect(at(state, "price")).toMatchObject({ color: "#111111", fill: "#222222" });
    const plain = at(run(state, { type: "standardColours", piece: "price" }), "price");
    expect(plain).not.toHaveProperty("color");
    expect(plain).not.toHaveProperty("fill");
    expect(run(start(), { type: "words", words: { headline: "A", desc: "B" } }).design.words).toMatchObject({
      headline: "A",
      desc: "B",
    });
  });

  it("[UT-WEB-024] hides a piece, forgets that it was picked, and shows it again", () => {
    const hidden = run(start(), { type: "select", piece: "logo" }, { type: "hide", piece: "logo" });
    expect(at(hidden, "logo").hidden).toBe(true);
    expect(hidden.selected).toBeNull();
    expect(at(run(hidden, { type: "show", piece: "logo" }), "logo")).not.toHaveProperty("hidden");
    const kept = run(start(), { type: "select", piece: "price" }, { type: "hide", piece: "logo" });
    expect(kept.selected).toBe("price");
  });

  it("[UT-WEB-024] adds a text, hides it or removes it, and gives it back", () => {
    const added = run(start(), { type: "addText", piece: "ex_1", words: "Your text" });
    expect(added.selected).toBe("ex_1");
    expect(added.design.words.ex_1).toBe("Your text");
    expect(at(run(added, { type: "hide", piece: "ex_1" }), "ex_1").hidden).toBe(true);
    const removed = run(added, { type: "remove", piece: "ex_1" });
    expect(removed.design.pieces).not.toHaveProperty("ex_1");
    expect(removed.design.words).not.toHaveProperty("ex_1");
    expect(removed.selected).toBeNull();
    expect(run(removed, { type: "undo" }).design).toEqual(added.design);
    expect(run(start(), { type: "remove", piece: "price" })).toEqual(start()); // only a text the person added can go
  });

  it("[UT-WEB-024] adds no more texts than the server draws", () => {
    let state = start();
    for (let i = 0; i < 8; i++) state = run(state, { type: "addText", piece: `ex_${String(i)}`, words: "x" });
    expect(Object.keys(state.design.pieces).filter((key) => key.startsWith("ex_"))).toHaveLength(6);
  });

  it("[UT-WEB-024] points and zooms the photo, and puts it back", () => {
    const state = run(start(), { type: "photo", focus: { fx: 130, fy: -2, zoom: 9 } });
    expect(at(state, "photo")).toMatchObject({ fx: 100, fy: 0, zoom: 4 });
    expect(at(run(state, { type: "photoReset" }), "photo")).toEqual(at(start(), "photo"));
    expect(at(run(state, { type: "photo", focus: { x: 0, y: 0, w: 2, h: 100 } }), "photo")).toMatchObject({ w: 5 });
  });

  it("[UT-WEB-024] changes the look of the whole ad", () => {
    const state = run(
      start(),
      { type: "colour", piece: "headline", part: "color", value: "#111111" },
      { type: "template", template: "sage" },
      { type: "background", background: "teal-wash" },
      { type: "adColour", value: "#abcdef" },
      { type: "panel", on: false },
    );
    expect(state.design).toMatchObject({
      template: "sage",
      background: "teal-wash",
      adColour: "#abcdef",
      panel: false,
    });
    expect(at(state, "headline")).not.toHaveProperty("color"); // the new colours count
    const square = run(state, { type: "select", piece: "price" }, { type: "size", size: "ig" });
    expect(square.design.size).toBe("ig");
    expect(at(square, "headline")).toEqual(at(start(), "headline"));
    expect(square.selected).toBeNull();
  });

  it("[UT-WEB-024] forgets a picked piece that is no longer there after going back", () => {
    const added = run(start(), { type: "addText", piece: "ex_1", words: "x" });
    expect(run(added, { type: "undo" }).selected).toBeNull();
  });

  it("[UT-WEB-024] opens another ad with a history of its own", () => {
    const other = { ...start().design, size: "ig" as const };
    const state = run(start(), { type: "move", piece: "price", x: 1, y: 1 }, { type: "open", design: other });
    expect(state).toMatchObject({ design: other, steps: [other], step: 0, selected: null });
  });
});
