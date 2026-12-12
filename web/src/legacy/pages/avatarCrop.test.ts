import { describe, expect, it } from "vitest";
import { cropSquare, dragFocus, frameStyle } from "./avatarCrop";

describe("cropSquare", () => {
  it("shows the whole short side at zoom 1", () => {
    expect(cropSquare(1000, 600, { zoom: 1, fx: 50, fy: 50 })).toEqual({ sx: 200, sy: 0, side: 600 });
  });
  it("zooms in on a smaller square and follows the focus", () => {
    const top = cropSquare(600, 1200, { zoom: 2, fx: 50, fy: 0 });
    expect(top.side).toBe(300);
    expect(top.sy).toBe(0);
    expect(cropSquare(600, 1200, { zoom: 2, fx: 50, fy: 100 }).sy).toBe(900);
  });
  it("keeps odd values inside the photo", () => {
    const c = cropSquare(500, 500, { zoom: 99, fx: 500, fy: -5 });
    expect(c.side).toBe(125);
    expect(c.sx).toBe(375);
    expect(c.sy).toBe(0);
  });
});

describe("dragFocus", () => {
  it("dragging down moves the focus up, and stays inside 0..100", () => {
    const moved = dragFocus(600, 1200, { zoom: 1, fx: 50, fy: 50 }, 300, 0, 100);
    expect(moved.fy).toBeLessThan(50);
    expect(dragFocus(600, 1200, { zoom: 1, fx: 50, fy: 5 }, 300, 0, 900).fy).toBe(0);
  });
  it("does nothing along a side that has no spare room", () => {
    expect(dragFocus(600, 1200, { zoom: 1, fx: 50, fy: 50 }, 300, 80, 0).fx).toBe(50);
  });
});

describe("frameStyle", () => {
  it("scales the photo so the chosen square fills the frame", () => {
    const s = frameStyle(1000, 600, { zoom: 1, fx: 50, fy: 50 }, 300);
    expect(s.height).toBe(300);
    expect(s.width).toBe(500);
    expect(s.left).toBe(-100);
  });
});
