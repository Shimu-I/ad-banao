import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { canRead, forReading, readPicture } from "./readPicture";

/** What the reader was asked, and what it answers. */
const reader = vi.hoisted((): { asked: string[]; ended: number; fails: string; options: object } => ({
  asked: [],
  ended: 0,
  fails: "",
  options: {},
}));
vi.mock("tesseract.js", () => ({
  default: {
    createWorker: (languages: string, _engine: number, options: object) => {
      if (reader.fails === "start") return Promise.reject(new Error("no reader"));
      reader.asked.push(languages);
      reader.options = options;
      return Promise.resolve({
        setParameters: () => Promise.resolve(),
        reinitialize: (next: string) => {
          reader.asked.push(next);
          return Promise.resolve();
        },
        recognize: () =>
          reader.fails === "read"
            ? Promise.reject(new Error("broke"))
            : Promise.resolve({ data: { text: `read ${String(reader.asked.length)}\n` } }),
        terminate: () => {
          reader.ended += 1;
          return Promise.resolve();
        },
      });
    },
  },
}));

const gray = (pixels: number[]) => new Uint8ClampedArray(pixels.flatMap((one) => [one, one, one, 255]));
const place = (piece: string, ...languages: ("en" | "bn")[]) => ({
  piece,
  languages,
  left: 10,
  top: 10,
  width: 50,
  height: 10,
});

describe("forReading", () => {
  const at = (sheet: ReturnType<typeof forReading>, x: number, y: number) => sheet.data[(y * sheet.width + x) * 4];

  it("makes the words black on white with a white edge around them", () => {
    // 3 x 3, grey, with one darker point in the middle
    const sheet = forReading(gray([200, 200, 200, 200, 100, 200, 200, 200, 200]), 3, 3, 2);
    expect([sheet.width, sheet.height]).toEqual([7, 7]);
    expect(at(sheet, 0, 0)).toBe(255);
    expect(at(sheet, 2, 2)).toBe(255);
    expect(at(sheet, 3, 3)).toBe(0);
    expect(sheet.data[3]).toBe(255);
  });

  it("turns light words on a dark ground around", () => {
    const sheet = forReading(gray([20, 20, 20, 20, 240, 20, 20, 20, 20]), 3, 3, 1);
    expect(at(sheet, 0, 0)).toBe(255);
    expect(at(sheet, 1, 1)).toBe(255);
    expect(at(sheet, 2, 2)).toBe(0);
  });

  it("leaves words blank that are almost as light as their ground: a person cannot read them either", () => {
    const sheet = forReading(gray([240, 240, 240, 240, 205, 240, 240, 240, 240]), 3, 3, 1);
    expect(new Set(sheet.data)).toEqual(new Set([255]));
  });

  it("leaves a part without words empty", () => {
    const sheet = forReading(gray([90, 90, 90, 90]), 2, 2, 1);
    expect(new Set(sheet.data)).toEqual(new Set([255]));
  });
});

describe("readPicture", () => {
  const close = vi.fn();
  let areas: number[][];

  beforeEach(() => {
    Object.assign(reader, { asked: [], ended: 0, fails: "", options: {} });
    areas = [];
    close.mockClear();
    vi.stubEnv("VITE_READ_BACK_FILES", "/assets/reader/");
    vi.stubGlobal("Worker", () => undefined);
    vi.stubGlobal("createImageBitmap", () => Promise.resolve({ width: 100, height: 200, close }));
    vi.stubGlobal(
      "ImageData",
      class {
        constructor(
          readonly data: Uint8ClampedArray,
          readonly width: number,
        ) {}
      },
    );
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue({
      drawImage: () => undefined,
      putImageData: () => undefined,
      getImageData: (...area: number[]) => {
        areas.push(area);
        return { data: new Uint8ClampedArray(area[2] * area[3] * 4) };
      },
    } as unknown as CanvasRenderingContext2D);
  });
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("reads each piece where the server says its words are, one language after the other", async () => {
    const said: string[] = [];
    const places = [place("headline", "bn"), place("price", "en"), place("button", "bn")];
    const read = await readPicture(new Blob(), places, (text) => said.push(text));

    expect(reader.asked).toEqual(["ben", "eng"]); // each language file is loaded once, and only when it is needed
    expect(read).toEqual([
      { piece: "headline", text: "read 1" },
      { piece: "button", text: "read 1" },
      { piece: "price", text: "read 2" },
    ]);
    expect(areas[0]).toEqual([8, 20, 55, 21]); // a little wider than the words, in pixels
    expect(said.at(-1)).toContain("3");
    expect([reader.ended, close.mock.calls.length]).toEqual([1, 1]);
  });

  it("takes every file from this site", async () => {
    await readPicture(new Blob(), [place("headline", "bn", "en")]);
    expect(reader.asked).toEqual(["ben+eng"]);
    expect(reader.options).toMatchObject({
      workerPath: "/assets/reader/worker.min.js",
      workerBlobURL: false,
      corePath: "/assets/reader/tesseract-core-simd-lstm.js",
      langPath: "/assets/reader",
      gzip: false,
      cacheMethod: "none",
    });
  });

  it("does not load the reader for an ad without words", async () => {
    expect(await readPicture(new Blob(), [])).toEqual([]);
    expect(reader.asked).toEqual([]);
  });

  it("gives the memory back when reading fails", async () => {
    reader.fails = "read";
    await expect(readPicture(new Blob(), [place("headline", "en")])).rejects.toThrow("broke");
    expect([reader.ended, close.mock.calls.length]).toEqual([1, 1]);
  });

  it("says so when the reader does not start", async () => {
    reader.fails = "start";
    await expect(readPicture(new Blob(), [place("headline", "en")])).rejects.toThrow("no reader");
  });

  it("gives up on a reader that never answers", async () => {
    vi.useFakeTimers();
    const { default: tesseract } = await import("tesseract.js");
    vi.spyOn(tesseract, "createWorker").mockReturnValue(new Promise(() => undefined));
    const reading = expect(readPicture(new Blob(), [place("headline", "en")])).rejects.toThrow("did not start");
    await vi.advanceTimersByTimeAsync(180_000);
    await reading;
    vi.useRealTimers();
  });

  it("is offered only where it can run", () => {
    expect(canRead()).toBe(true);
    vi.stubEnv("VITE_READ_BACK_FILES", "");
    expect(canRead()).toBe(false);
    vi.stubEnv("VITE_READ_BACK_FILES", "/assets/reader/");
    vi.stubGlobal("Worker", undefined);
    expect(canRead()).toBe(false);
  });
});
