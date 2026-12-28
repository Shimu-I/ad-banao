/** Cropping a profile photo to a square: the person drags and zooms, we cut that square out. Pure maths + a canvas. */

export type Crop = { zoom: number; fx: number; fy: number }; // zoom 1..3; fx, fy 0..100 = which part shows

/** The square of the original photo that is shown, in the photo's own pixels. */
export function cropSquare(natW: number, natH: number, crop: Crop) {
  const zoom = Math.min(Math.max(crop.zoom, 1), 4);
  const side = Math.min(natW, natH) / zoom;
  const fx = Math.min(Math.max(crop.fx, 0), 100);
  const fy = Math.min(Math.max(crop.fy, 0), 100);
  return { sx: (natW - side) * (fx / 100), sy: (natH - side) * (fy / 100), side };
}

/** Dragging the photo by (dx, dy) pixels inside a frame `frame` pixels wide: the new focus. */
export function dragFocus(natW: number, natH: number, crop: Crop, frame: number, dx: number, dy: number): Crop {
  const { side } = cropSquare(natW, natH, crop);
  const perPx = side / frame; // photo pixels per screen pixel
  const spanX = natW - side;
  const spanY = natH - side;
  const clamp = (n: number) => Math.min(Math.max(n, 0), 100);
  return {
    zoom: crop.zoom,
    fx: spanX > 0 ? clamp(crop.fx - ((dx * perPx) / spanX) * 100) : crop.fx,
    fy: spanY > 0 ? clamp(crop.fy - ((dy * perPx) / spanY) * 100) : crop.fy,
  };
}

/** CSS for the photo inside a square frame of `frame` pixels so the chosen square fills it. */
export function frameStyle(natW: number, natH: number, crop: Crop, frame: number) {
  const { sx, sy, side } = cropSquare(natW, natH, crop);
  const scale = frame / side;
  return { width: natW * scale, height: natH * scale, left: -sx * scale, top: -sy * scale };
}

export function cutSquare(
  img: CanvasImageSource & { naturalWidth: number; naturalHeight: number },
  crop: Crop,
  out = 512,
): Promise<Blob> {
  const { sx, sy, side } = cropSquare(img.naturalWidth, img.naturalHeight, crop);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = out;
  const ctx = canvas.getContext("2d");
  if (!ctx) return Promise.reject(new Error("no canvas"));
  ctx.drawImage(img, sx, sy, side, side, 0, 0, out, out);
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (b) => {
        if (b) resolve(b);
        else reject(new Error("could not make the picture"));
      },
      "image/jpeg",
      0.92,
    );
  });
}
