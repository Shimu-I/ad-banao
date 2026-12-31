import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  applyMask,
  cutoutEnabled,
  cutoutSupported,
  fitWithin,
  hasGpu,
  maskOf,
  MODEL_SIDE,
  modelInput,
  removeBackground,
} from "./cutout";

/** What the two runtimes were asked, and what they answer. */
const ort = vi.hoisted(() => ({
  used: [] as string[],
  released: 0,
  fails: "",
  answer: [] as number[],
}));
const runtime = vi.hoisted(() => () => ({
  env: { wasm: {} },
  Tensor: vi.fn(),
  InferenceSession: {
    create: (_model: Uint8Array, { executionProviders: [way] }: { executionProviders: string[] }) => {
      ort.used.push(way);
      return Promise.resolve({
        inputNames: ["in"],
        outputNames: ["out"],
        run: () =>
          ort.fails.includes(way)
            ? Promise.reject(new Error(`${way} broke`))
            : Promise.resolve({ out: { getData: () => Promise.resolve(Float32Array.from(ort.answer)) } }),
        release: () => {
          ort.released += 1;
          return Promise.resolve();
        },
      });
    },
  },
}));
vi.mock("onnxruntime-web/wasm", runtime);
vi.mock("onnxruntime-web/webgpu", runtime);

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

describe("what goes into the model and what comes out", () => {
  it("gives the colours one after the other, around zero, and leaves out the alpha", () => {
    const input = modelInput(new Uint8ClampedArray([200, 0, 100, 7, 0, 200, 100, 9]));
    expect(input).toHaveLength(6);
    expect(input[0]).toBeCloseTo((1 - 0.485) / 0.229); // the brightest value of the picture counts as 1
    expect(input[1]).toBeCloseTo(-0.485 / 0.229);
    expect(input[3]).toBeCloseTo((1 - 0.456) / 0.224);
    expect(input[4]).toBeCloseTo((0.5 - 0.406) / 0.225);
    expect([...modelInput(new Uint8ClampedArray(4))].every(Number.isFinite)).toBe(true);
  });

  it("stretches the answer to a mask, and says so when no product was found", () => {
    expect([...maskOf([0.1, 0.5, 0.9])]).toEqual([0, 128, 255]);
    expect(() => maskOf([0.01, 0.2])).toThrow("no product was found");
    expect(() => maskOf([0.7, 0.7])).toThrow("no product was found");
    expect(() => maskOf([])).toThrow("no mask");
  });
});

describe("the way the model is run", () => {
  const card = (adapter: object | null) => ({ requestAdapter: () => Promise.resolve(adapter) });

  it("uses the graphics card only when there is a real one and enough memory", async () => {
    expect(await hasGpu({})).toBe(false);
    expect(await hasGpu({ gpu: card(null) })).toBe(false);
    expect(await hasGpu({ gpu: { requestAdapter: () => Promise.reject(new Error("no")) } })).toBe(false);
    expect(await hasGpu({ gpu: card({}), deviceMemory: 2 })).toBe(false);
    expect(await hasGpu({ gpu: card({ info: { isFallbackAdapter: true } }) })).toBe(false);
    expect(await hasGpu({ gpu: card({ isFallbackAdapter: true }) })).toBe(false);
    expect(await hasGpu({ gpu: card({ info: { architecture: "swiftshader" } }) })).toBe(false);
    expect(await hasGpu({ gpu: card({}), deviceMemory: 8 })).toBe(true);
    expect(await hasGpu({ gpu: card({ info: { architecture: "gen-12" } }) })).toBe(true);
  });

  describe("on a photo", () => {
    const drawn: ImageData[] = [];
    const modelBytes = (length: number) => vi.fn(() => Promise.resolve(new Response(new Uint8Array(length))));
    const seen = () => [ort.used, ort.released];

    beforeEach(() => {
      Object.assign(ort, { used: [], released: 0, fails: "", answer: Array(MODEL_SIDE ** 2).fill(0) });
      ort.answer[0] = 1;
      drawn.length = 0;
      vi.stubEnv("VITE_FEATURE_CUTOUT", "true");
      vi.stubGlobal("fetch", modelBytes(4_574_861));
      vi.stubGlobal("createImageBitmap", () => Promise.resolve({ width: 2048, height: 1024, close: vi.fn() }));
      vi.stubGlobal(
        "ImageData",
        class {
          constructor(
            public data: Uint8ClampedArray,
            public width: number,
          ) {}
        },
      );
      vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockImplementation((() => ({
        drawImage: vi.fn(),
        getImageData: (_x: number, _y: number, w: number, h: number) => ({
          data: new Uint8ClampedArray(w * h * 4).fill(90),
        }),
        putImageData: (picture: ImageData) => drawn.push(picture),
      })) as never);
      vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation(function (this: HTMLCanvasElement, done) {
        done(new Blob([`${String(this.width)}x${String(this.height)}`]));
      });
    });
    afterEach(() => {
      vi.unstubAllGlobals();
      vi.unstubAllEnvs();
      vi.restoreAllMocks();
    });

    it("gives a smaller picture with the mask as its clear parts and frees the memory", async () => {
      const say = vi.fn();
      const cut = await removeBackground(new Blob(["photo"]), say);
      expect(await cut.text()).toBe("1024x512");
      expect(drawn[0].data.slice(0, 8)).toEqual(Uint8ClampedArray.of(90, 90, 90, 255, 90, 90, 90, 0));
      expect(seen()).toEqual([["wasm"], 1]);
      expect(say).toHaveBeenCalledWith(expect.stringContaining("100%"));
    });

    it("goes on without the graphics card when that fails", async () => {
      vi.stubGlobal("navigator", { gpu: card({}), deviceMemory: 8 });
      ort.fails = "webgpu";
      const say = vi.fn();
      await removeBackground(new Blob(["photo"]), say);
      expect(seen()).toEqual([["webgpu", "wasm"], 2]);
      expect(say).toHaveBeenCalledWith(expect.stringContaining("slower"));
    });

    it("says why when nothing works, and never runs a broken download", async () => {
      ort.fails = "wasm";
      await expect(removeBackground(new Blob(["photo"]))).rejects.toThrow("wasm broke");
      expect(seen()).toEqual([["wasm"], 1]);
      for (const length of [10, 5_000_000]) {
        vi.stubGlobal("fetch", modelBytes(length));
        await expect(removeBackground(new Blob(["photo"]))).rejects.toThrow("not the one expected");
      }
      vi.stubGlobal("fetch", () => Promise.resolve(new Response("", { status: 404 })));
      await expect(removeBackground(new Blob(["photo"]))).rejects.toThrow("404");
      expect(seen()).toEqual([["wasm"], 1]);
    });
  });

  it("is offered only where WebAssembly runs", () => {
    expect(cutoutSupported()).toBe(true);
    vi.stubGlobal("WebAssembly", undefined);
    expect(cutoutSupported()).toBe(false);
    vi.unstubAllGlobals();
  });
});
