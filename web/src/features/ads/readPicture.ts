/* Reads the words of a finished ad back out of its picture, in the browser, with Tesseract.js (Apache-2.0).

Nothing is sent to another company. The reader, its WebAssembly and the language files are files of this site
(vite.config.ts); they are loaded when somebody asks for this check, and only for the languages of the ad. What was read
goes to our server, which compares it with the ad's words (ADR 0060). */

import i18n from "@/shared/i18n";
import type { components } from "@/shared/api/schema";

/** Where one piece has its words, in percent of the picture. */
export type WordsPlace = components["schemas"]["WordsPlace"];
/** What was read in one piece. */
export type ReadWords = components["schemas"]["ReadWords"];

const LANGUAGE_FILES = { bn: "ben", en: "eng" } as const;
const LSTM_ONLY = 1; // the engine that the small language files are for
const ONE_BLOCK = "6"; // how the words stand: one even block of text
const START_LIMIT = 180_000; // ms; a phone on a slow network needs a minute or two for the files
const EDGE = 20; // pixels of plain ground around the words; without it the first and last letters are misread
const BESIDE = [2, 3]; // pixels left and right of the words, for letters that reach out of their box
const DARK = 128;
const WHITE = 255;
const FAINT = 48; // of 255: words that differ less from their ground are not made clearer than a person sees them

const folder = () => (import.meta.env.VITE_READ_BACK_FILES as string | undefined) ?? "";

/** Whether this build has the reader and this browser can run it. */
export function canRead(): boolean {
  return folder() !== "" && typeof WebAssembly === "object" && typeof Worker === "function";
}

/**
 * The words in black on white, with a plain edge: what the reader knows best.
 *
 * @param pixels - RGBA, as a canvas gives them.
 * @returns RGBA pixels of a sheet that is bigger by the edge on each side.
 */
export function forReading(pixels: Uint8ClampedArray, width: number, height: number, edge = EDGE) {
  const gray = new Float32Array(width * height);
  for (let i = 0; i < gray.length; i++)
    gray[i] = 0.299 * pixels[i * 4] + 0.587 * pixels[i * 4 + 1] + 0.114 * pixels[i * 4 + 2];
  const low = gray.reduce((one, other) => Math.min(one, other), WHITE);
  const spread = gray.reduce((one, other) => Math.max(one, other), 0) - low;
  const clear = gray.map((one) => (spread >= FAINT ? ((one - low) / spread) * WHITE : WHITE));
  // The ground is what lies at the rim of the part.
  const rim = clear.filter((_, i) => {
    const x = i % width;
    return x === 0 || x === width - 1 || i < width || i >= clear.length - width;
  });
  const dark = rim.sort()[Math.floor(rim.length / 2)] < DARK;

  const sheet = { width: width + 2 * edge, height: height + 2 * edge };
  const data = new Uint8ClampedArray(sheet.width * sheet.height * 4).fill(WHITE);
  for (let y = 0; y < height; y++)
    for (let x = 0; x < width; x++) {
      const value = clear[y * width + x];
      const at = ((y + edge) * sheet.width + x + edge) * 4;
      data.fill(dark ? WHITE - value : value, at, at + 3);
    }
  return { ...sheet, data };
}

/** One piece of the picture on a canvas of its own, ready for the reader. */
function partOf(picture: ImageBitmap, place: WordsPlace): HTMLCanvasElement {
  const left = Math.max(Math.floor((place.left / 100) * picture.width) - BESIDE[0], 0);
  const top = Math.floor((place.top / 100) * picture.height);
  const right = Math.min(Math.floor(((place.left + place.width) / 100) * picture.width) + BESIDE[1], picture.width);
  const bottom = Math.min(Math.floor(((place.top + place.height) / 100) * picture.height) + 1, picture.height);
  const canvas = document.createElement("canvas");
  canvas.width = picture.width;
  canvas.height = picture.height;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) throw new Error("no canvas");
  ctx.drawImage(picture, 0, 0);
  const width = Math.max(right - left, 1);
  const height = Math.max(bottom - top, 1);
  const sheet = forReading(ctx.getImageData(left, top, width, height).data, width, height);
  canvas.width = sheet.width; // this also empties it
  canvas.height = sheet.height;
  ctx.putImageData(new ImageData(sheet.data, sheet.width), 0, 0);
  return canvas;
}

async function startReader(languages: string) {
  const { default: tesseract } = await import("tesseract.js");
  const files = folder().replace(/\/$/, "");
  const starting = tesseract.createWorker(languages, LSTM_ONLY, {
    workerPath: `${files}/worker.min.js`,
    workerBlobURL: false, // the page policy allows only workers that are files of this site
    corePath: `${files}/tesseract-core-simd-lstm.js`,
    langPath: files,
    gzip: false, // the server sends them compressed and the browser unpacks them
    cacheMethod: "none", // the browser keeps the files anyway
    errorHandler: () => undefined, // the promise says it too
  });
  // A core that cannot be loaded gives no error, only silence.
  let timer: ReturnType<typeof setTimeout> | undefined;
  const silence = new Promise<never>((_, reject) => {
    timer = setTimeout(() => {
      reject(new Error("the reader did not start"));
      void starting.then((late) => late.terminate()).catch(() => undefined);
    }, START_LIMIT);
  });
  return Promise.race([starting, silence]).finally(() => {
    clearTimeout(timer);
  });
}

/**
 * Reads each piece of an ad's picture.
 *
 * @param picture - The finished picture.
 * @param places - Where its words are, and in which languages.
 * @param say - Told how far it is, in the page's language.
 */
export async function readPicture(
  picture: Blob,
  places: WordsPlace[],
  say: (text: string) => void = () => undefined,
): Promise<ReadWords[]> {
  const jobs = places
    .map((place) => ({ place, languages: place.languages.map((one) => LANGUAGE_FILES[one]).join("+") }))
    .sort((one, other) => one.languages.localeCompare(other.languages)); // changing the language takes time
  if (!jobs.length) return [];
  say(i18n.t("ads.read.loading"));
  let current = jobs[0].languages;
  const reader = await startReader(current);
  const bitmap = await createImageBitmap(picture).catch(async (error: unknown) => {
    await reader.terminate();
    throw error;
  });
  const settings = { tessedit_pageseg_mode: ONE_BLOCK as never, user_defined_dpi: "300" };
  const read: ReadWords[] = [];
  try {
    await reader.setParameters(settings);
    for (const [index, { place, languages }] of jobs.entries()) {
      say(i18n.t("ads.read.reading", { n: index + 1, of: jobs.length }));
      if (languages !== current) {
        await reader.reinitialize(languages);
        await reader.setParameters(settings);
        current = languages;
      }
      const { data } = await reader.recognize(partOf(bitmap, place));
      read.push({ piece: place.piece, text: data.text.trim() });
    }
  } finally {
    bitmap.close();
    await reader.terminate();
  }
  return read;
}
