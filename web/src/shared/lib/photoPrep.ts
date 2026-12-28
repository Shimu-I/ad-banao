/**
 * A photo within the upload limit is sent exactly as it is, full quality. Only an extreme file (over about 11 MB or 24
 * megapixels, such as a 50-megapixel shot) is re-saved as a high-quality JPEG with the long side at most 4000 px, which is
 * still far more than any ad needs. The file on the user's device is never touched.
 */

/** The largest file that is sent as it is. */
export const LIMIT_BYTES = 11 * 1024 * 1024; // a little under the server's 12 MB
/** The long side of a photo that was made smaller, in pixels. */
export const MAX_SIDE = 4000;
/** The most pixels that are sent as they are. */
export const MAX_PIXELS = 24_000_000; // a little under the server's 25 megapixels
const LOOK_ABOVE_BYTES = 2 * 1024 * 1024; // smaller files cannot be that many pixels, so they are not even decoded
const QUALITIES = [0.95, 0.9, 0.85, 0.8];

/** A photo that was read, and how to draw it at another size. */
export type Decoded = {
  width: number;
  height: number;
  draw: (w: number, h: number) => Promise<(q: number) => Promise<Blob | null>>;
};

/** Real browser version: decode with the camera's rotation applied, then draw on a canvas. */
export async function browserDecode(file: Blob): Promise<Decoded> {
  const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  return {
    width: bitmap.width,
    height: bitmap.height,
    draw: (w, h) => {
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      if (!ctx) throw new Error("no canvas");
      ctx.fillStyle = "#ffffff"; // JPEG has no see-through parts
      ctx.fillRect(0, 0, w, h);
      ctx.drawImage(bitmap, 0, 0, w, h);
      return Promise.resolve(
        (q) =>
          new Promise((resolve) => {
            canvas.toBlob(resolve, "image/jpeg", q);
          }),
      );
    },
  };
}

/** Returns the same file when it already fits; otherwise a smaller JPEG copy. If anything goes wrong the
 *  original is returned, and the server's own message explains the problem. */
export async function prepareForUpload(
  file: File,
  decode: (f: Blob) => Promise<Decoded> = browserDecode,
): Promise<File> {
  if (file.size <= LOOK_ABOVE_BYTES) return file;
  try {
    const img = await decode(file);
    if (file.size <= LIMIT_BYTES && img.width * img.height <= MAX_PIXELS) return file; // fits: sent exactly as it is
    const scale = Math.min(1, MAX_SIDE / Math.max(img.width, img.height));
    const encode = await img.draw(Math.round(img.width * scale), Math.round(img.height * scale));
    for (const q of QUALITIES) {
      const blob = await encode(q);
      if (blob && blob.size <= LIMIT_BYTES) {
        const name = file.name.replace(/\.[^.]+$/, "") || "photo";
        return new File([blob], `${name}.jpg`, { type: "image/jpeg" });
      }
    }
  } catch {
    /* fall through to the original */
  }
  return file;
}
