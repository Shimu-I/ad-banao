import { afterEach, describe, expect, it, vi } from "vitest";

import { applyMask, cutoutEnabled, fitWithin, removeBackground } from "./cutout";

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

describe("the VITE_FEATURE_CUTOUT flag", () => {
  afterEach(() => vi.unstubAllEnvs());

  it('[UT-WEB-043] is off unless it is exactly "true"', () => {
    expect(cutoutEnabled(undefined)).toBe(false);
    expect(cutoutEnabled("")).toBe(false);
    expect(cutoutEnabled("false")).toBe(false);
    expect(cutoutEnabled("1")).toBe(false);
    expect(cutoutEnabled("true")).toBe(true);
  });

  it("[UT-WEB-043] is off by default and on when the build sets it", () => {
    vi.stubEnv("VITE_FEATURE_CUTOUT", "");
    expect(cutoutEnabled()).toBe(false);
    vi.stubEnv("VITE_FEATURE_CUTOUT", "true");
    expect(cutoutEnabled()).toBe(true);
  });

  it("[UT-WEB-044] when off, removeBackground refuses before loading the library or the model", async () => {
    vi.stubEnv("VITE_FEATURE_CUTOUT", "");
    const say = vi.fn();
    await expect(removeBackground(new Blob(["x"]), say)).rejects.toThrow("turned off");
    expect(say).not.toHaveBeenCalled();
  });
});
