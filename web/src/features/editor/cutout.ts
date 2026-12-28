/* Remove the background of a product photo in the browser, with BiRefNet-lite (MIT).

Nothing is sent to our server and nothing is applied on its own: the create page calls removeBackground() only when the
user presses "Remove background", and the original photo is never changed (we return a new PNG).

The library (Transformers.js, Apache-2.0) is loaded the first time it is needed, so people who never press the button
download nothing. The model comes from the Hugging Face hub and is cached by the browser after the first use. */

import i18n from "@/shared/i18n";

// Pinned on purpose. Moving to a newer major version needs a re-test on the live site.
export const TRANSFORMERS_URL = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1";
export const MODEL_ID = "onnx-community/BiRefNet_lite";
const MAX_SIDE = 1600; // bigger photos are scaled down first, so a phone does not run out of memory

export type Progress = (message: string) => void;

/** Put a 0-255 mask into the alpha channel of RGBA pixels (same width and height). Returns the pixels it was given. */
export function applyMask(rgba: Uint8ClampedArray, mask: ArrayLike<number>): Uint8ClampedArray {
  if (mask.length * 4 !== rgba.length) throw new Error("mask and picture are not the same size");
  for (let i = 0; i < mask.length; i++) rgba[i * 4 + 3] = mask[i];
  return rgba;
}

/** Scale (width, height) down so that the longer side is at most `max`. Never scales up. */
export function fitWithin(width: number, height: number, max: number): [number, number] {
  const k = Math.min(1, max / Math.max(width, height));
  return [Math.max(Math.round(width * k), 1), Math.max(Math.round(height * k), 1)];
}

/** True only when the build sets VITE_FEATURE_CUTOUT=true. Off by default: the model is a 220 MB first-time download,
and docs/archive/33-ad-tools.md says the feature is hidden rather than kept when it is too slow in the browser. */
export function cutoutEnabled(
  flag: string | undefined = import.meta.env.VITE_FEATURE_CUTOUT as string | undefined,
): boolean {
  return flag === "true";
}

export function cutoutSupported(): boolean {
  return typeof WebAssembly === "object" && typeof document !== "undefined";
}

function canvasToBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob((b) => {
      if (b) resolve(b);
      else reject(new Error("could not make the picture"));
    }, "image/png");
  });
}

async function loadPixels(photo: Blob): Promise<{ canvas: HTMLCanvasElement; width: number; height: number }> {
  const bitmap = await createImageBitmap(photo, { imageOrientation: "from-image" });
  const [width, height] = fitWithin(bitmap.width, bitmap.height, MAX_SIDE);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("no canvas");
  ctx.drawImage(bitmap, 0, 0, width, height);
  bitmap.close();
  return { canvas, width, height };
}

// The parts of Transformers.js we use. It is loaded from a URL, so there are no bundled types.
type Tensor = { sigmoid(): Tensor; mul(n: number): Tensor; to(type: string): Tensor; 0: Tensor };
type RawImg = { width: number; height: number; resize(w: number, h: number): Promise<RawImg>; data: Uint8ClampedArray };
type Lib = {
  env: { allowLocalModels: boolean };
  AutoModel: {
    from_pretrained(id: string, o: object): Promise<(i: object) => Promise<Record<string, Tensor | undefined>>>;
  };
  AutoProcessor: { from_pretrained(id: string): Promise<(img: RawImg) => Promise<{ pixel_values: unknown }>> };
  RawImage: { fromBlob(b: Blob): Promise<RawImg>; fromTensor(t: Tensor): RawImg };
};

let libPromise: Promise<Lib> | null = null;
function loadLib(): Promise<Lib> {
  libPromise ??= import(/* @vite-ignore */ TRANSFORMERS_URL).then((m) => m as Lib);
  libPromise.catch(() => (libPromise = null)); // let the user try again after a failed download
  return libPromise;
}

type Loaded = { model: (i: object) => Promise<Record<string, Tensor | undefined>>; processor: unknown; device: string };
let modelPromise: Promise<Loaded> | null = null;
let skipGpu = false; // set when the graphics path failed once; the plain CPU path (wasm) is slower but works everywhere

async function loadModel(lib: Lib, say: Progress): Promise<Loaded> {
  const onFile = (p: { status?: string; file?: string; progress?: number }) => {
    if (p.status === "progress" && typeof p.progress === "number")
      say(i18n.t("editor.cut.model", { n: Math.round(p.progress) }));
  };
  const hasGpu = !skipGpu && typeof navigator !== "undefined" && "gpu" in navigator;
  const attempts = hasGpu
    ? [
        { device: "webgpu", dtype: "fp16" },
        { device: "wasm", dtype: "fp32" },
      ]
    : [{ device: "wasm", dtype: "fp32" }];
  let lastError: unknown = null;
  for (const a of attempts) {
    try {
      const model = await lib.AutoModel.from_pretrained(MODEL_ID, { ...a, progress_callback: onFile });
      const processor = await lib.AutoProcessor.from_pretrained(MODEL_ID);
      return { model, processor, device: a.device };
    } catch (e) {
      lastError = e; // try the next device
    }
  }
  throw lastError instanceof Error ? lastError : new Error("model did not load");
}

/** The photo with its background removed, as a transparent PNG. The input blob is not changed. */
export async function removeBackground(photo: Blob, say: Progress = () => {}): Promise<Blob> {
  if (!cutoutEnabled()) throw new Error("background removal is turned off");
  say(i18n.t("editor.cut.preparing"));
  const lib = await loadLib();
  try {
    return await run(lib, photo, say);
  } catch (e) {
    const loaded = modelPromise ? await modelPromise.catch(() => null) : null;
    if (loaded && loaded.device === "webgpu") {
      // The graphics path loaded but failed while working (common with fp16). Start again on the CPU path.
      skipGpu = true;
      modelPromise = null;
      say(i18n.t("editor.cut.slower"));
      return run(lib, photo, say);
    }
    throw e;
  }
}

async function run(lib: Lib, photo: Blob, say: Progress): Promise<Blob> {
  modelPromise ??= loadModel(lib, say);
  modelPromise.catch(() => (modelPromise = null));
  const { model, processor } = await modelPromise;

  say(i18n.t("editor.cut.finding"));
  const { canvas, width, height } = await loadPixels(photo);
  const small = await lib.RawImage.fromBlob(await canvasToBlob(canvas));
  const { pixel_values } = await (processor as (img: RawImg) => Promise<{ pixel_values: unknown }>)(small);
  const out = await model({ input_image: pixel_values });
  const first = out.output_image ?? Object.values(out)[0];
  if (!first) throw new Error("the model gave no mask");
  const mask = await lib.RawImage.fromTensor(first[0].sigmoid().mul(255).to("uint8")).resize(width, height);

  const ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("no canvas");
  const pixels = ctx.getImageData(0, 0, width, height);
  applyMask(pixels.data, mask.data);
  ctx.putImageData(pixels, 0, 0);
  return canvasToBlob(canvas);
}
