/* Remove the background of a product photo in the browser, with u2netp (Apache-2.0), a small model that finds the main thing
in a picture, run by ONNX Runtime Web (MIT).

Nothing is sent away while it works, and nothing is applied on its own: the create page calls removeBackground() only when the
user presses "Remove background". The original photo is never changed. The server uses only the outline of the result and
cuts the product out of the stored photo itself (ADR 0055).

The model and the runtime are files of this site. They are loaded the first time they are needed, so people who never press
the button download nothing, and the browser keeps them. */

import { apiFetch } from "@/shared/api/client";
import i18n from "@/shared/i18n";

/** The model looks at a square of this many pixels. */
export const MODEL_SIDE = 320;
const MODEL_BYTES = 4_574_861;
const MAX_SIDE = 1024; // the result is a preview and an outline; the mask is no finer than the model's square
const LEAST_MEMORY = 4; // GB: below it the graphics path, whose runtime is twice as big, is not tried
const MEAN = [0.485, 0.456, 0.406]; // what the model was trained with, per colour
const SPREAD = [0.229, 0.224, 0.225];
const LEAST_SURE = 0.3; // of 1: when no point is surer than this, there is no product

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

/** The pixels as the model wants them: all reds, then all greens, then all blues, around zero. */
export function modelInput(rgba: Uint8ClampedArray): Float32Array {
  const count = rgba.length / 4;
  let brightest = 1;
  for (let i = 0; i < rgba.length; i++) if (i % 4 !== 3 && rgba[i] > brightest) brightest = rgba[i];
  const input = new Float32Array(count * 3);
  for (let i = 0; i < count; i++)
    for (let c = 0; c < 3; c++) input[c * count + i] = (rgba[i * 4 + c] / brightest - MEAN[c]) / SPREAD[c];
  return input;
}

/** The model's answer, from 0 (background) to 1 (product) for each point, as a mask from 0 to 255. */
export function maskOf(answer: ArrayLike<number>): Uint8ClampedArray {
  let low = Infinity;
  let high = -Infinity;
  for (let i = 0; i < answer.length; i++) {
    low = Math.min(low, answer[i]);
    high = Math.max(high, answer[i]);
  }
  if (!Number.isFinite(low) || !Number.isFinite(high)) throw new Error("the model gave no mask");
  if (high < LEAST_SURE || high === low) throw new Error(i18n.t("editor.cut.none"));
  return Uint8ClampedArray.from(answer, (value) => ((value - low) / (high - low)) * 255);
}

/** True only when the build sets VITE_FEATURE_CUTOUT=true, which vite.config.ts does unless it is set to something else. */
export function cutoutEnabled(
  flag: string | undefined = import.meta.env.VITE_FEATURE_CUTOUT as string | undefined,
): boolean {
  return flag === "true";
}

/** Whether this browser can run the model. */
export function cutoutSupported(): boolean {
  return typeof WebAssembly === "object" && typeof document !== "undefined";
}

/** An empty canvas and the way to draw on it. */
function sheet(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) throw new Error("no canvas");
  return [canvas, ctx];
}

function canvasToBlob(canvas: HTMLCanvasElement): Promise<Blob> {
  return new Promise((resolve, reject) => {
    // WebP keeps clear parts and is a tenth of a PNG; a browser that cannot write it (Safari) makes a PNG.
    canvas.toBlob(
      (b) => {
        if (b) resolve(b);
        else reject(new Error("could not make the picture"));
      },
      "image/webp",
      0.9,
    );
  });
}

/** The parts of WebGPU and of the device's memory that are asked for; not every browser has them. */
type Device = { gpu?: { requestAdapter: () => Promise<Adapter | null> }; deviceMemory?: number };
type Adapter = { isFallbackAdapter?: boolean; info?: { isFallbackAdapter?: boolean; architecture?: string } };

/** Whether to try the graphics card. One imitated in software counts as none: it takes 30 s where the processor takes 2. */
export async function hasGpu(device: Device = navigator): Promise<boolean> {
  if (!device.gpu || (device.deviceMemory ?? LEAST_MEMORY) < LEAST_MEMORY) return false;
  const adapter = await device.gpu.requestAdapter().catch(() => null);
  if (!adapter) return false;
  const { info, isFallbackAdapter } = adapter;
  return !(isFallbackAdapter || info?.isFallbackAdapter || info?.architecture === "swiftshader");
}

async function runtime(gpu: boolean) {
  const [ort, wasm] = gpu
    ? await Promise.all([
        import("onnxruntime-web/webgpu"),
        import("onnxruntime-web/ort-wasm-simd-threaded.asyncify.wasm?url"),
      ])
    : await Promise.all([import("onnxruntime-web/wasm"), import("onnxruntime-web/ort-wasm-simd-threaded.wasm?url")]);
  ort.env.wasm.wasmPaths = { wasm: wasm.default };
  ort.env.wasm.numThreads = 1; // more need headers that would shut out the pictures of the bucket
  ort.env.logLevel = "error";
  return ort;
}

async function loadModel(say: Progress): Promise<Uint8Array> {
  const { default: address } = await import("@rmbg/model-u2netp/u2netp.onnx?url");
  const answer = await apiFetch(address);
  if (!answer.ok || !answer.body) throw new Error(`HTTP ${String(answer.status)}`);
  const reader = answer.body.getReader();
  const model = new Uint8Array(MODEL_BYTES);
  let read = 0;
  for (let part = await reader.read(); !part.done; part = await reader.read()) {
    if (read + part.value.length > MODEL_BYTES) throw new Error("the model is not the one expected");
    model.set(part.value, read);
    read += part.value.length;
    say(i18n.t("editor.cut.model", { n: Math.round((read / MODEL_BYTES) * 100) }));
  }
  if (read !== MODEL_BYTES) throw new Error("the model is not the one expected");
  return model;
}

/** What the model says about a square of pixels. The memory it used is given back at once. */
async function ask(gpu: boolean, model: Uint8Array, pixels: Uint8ClampedArray): Promise<Uint8ClampedArray> {
  const ort = await runtime(gpu);
  const session = await ort.InferenceSession.create(model, { executionProviders: [gpu ? "webgpu" : "wasm"] });
  try {
    const input = new ort.Tensor("float32", modelInput(pixels), [1, 3, MODEL_SIDE, MODEL_SIDE]);
    const out = await session.run({ [session.inputNames[0]]: input });
    return maskOf((await out[session.outputNames[0]].getData()) as Float32Array);
  } finally {
    await session.release();
  }
}

/** The photo with its background removed, as a new picture with clear parts. The input blob is not changed. */
export async function removeBackground(photo: Blob, say: Progress = () => {}): Promise<Blob> {
  if (!cutoutEnabled()) throw new Error("background removal is turned off");
  say(i18n.t("editor.cut.preparing"));
  const bitmap = await createImageBitmap(photo, { imageOrientation: "from-image" });
  const [width, height] = fitWithin(bitmap.width, bitmap.height, MAX_SIDE);
  const [canvas, ctx] = sheet(width, height);
  ctx.drawImage(bitmap, 0, 0, width, height);
  bitmap.close(); // a phone's photo takes 50 MB and more
  const [square, small] = sheet(MODEL_SIDE, MODEL_SIDE);
  small.imageSmoothingQuality = "high";
  small.drawImage(canvas, 0, 0, MODEL_SIDE, MODEL_SIDE);
  const seen = small.getImageData(0, 0, MODEL_SIDE, MODEL_SIDE);

  const model = await loadModel(say);
  say(i18n.t("editor.cut.finding"));
  const gpu = await hasGpu();
  const mask = await ask(gpu, model, seen.data).catch((error: unknown) => {
    if (!gpu) throw error;
    say(i18n.t("editor.cut.slower")); // graphics drivers fail in many ways; the processor gives the same answer
    return ask(false, model, seen.data);
  });

  // The mask as a picture of its own, so that the browser makes it bigger smoothly.
  small.putImageData(new ImageData(applyMask(seen.data, mask) as Uint8ClampedArray<ArrayBuffer>, MODEL_SIDE), 0, 0);
  const [, wide] = sheet(width, height);
  wide.imageSmoothingQuality = "high";
  wide.drawImage(square, 0, 0, width, height);
  const big = wide.getImageData(0, 0, width, height).data;
  const pixels = ctx.getImageData(0, 0, width, height);
  for (let i = 3; i < big.length; i += 4) pixels.data[i] = big[i];
  ctx.putImageData(pixels, 0, 0);
  return canvasToBlob(canvas);
}
