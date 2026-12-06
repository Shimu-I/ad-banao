import { describe, expect, it } from "vitest";

import { applyMask, fitWithin } from "./cutout";

describe("applyMask", () => {
  it("writes the mask into the alpha channel and leaves the colours alone", () => {
    const rgba = new Uint8ClampedArray([10, 20, 30, 255, 40, 50, 60, 255]);
    applyMask(rgba, [0, 200]);
    expect(Array.from(rgba)).toEqual([10, 20, 30, 0, 40, 50, 60, 200]);
  });

  it("refuses a mask of the wrong size", () => {
    expect(() => applyMask(new Uint8ClampedArray(8), [1, 2, 3])).toThrow();
  });
});

describe("fitWithin", () => {
  it("scales a big photo down and keeps its shape", () => {
    expect(fitWithin(3200, 1600, 1600)).toEqual([1600, 800]);
    expect(fitWithin(1000, 4000, 1600)).toEqual([400, 1600]);
  });

  it("never scales a small photo up", () => {
    expect(fitWithin(800, 600, 1600)).toEqual([800, 600]);
  });
});
