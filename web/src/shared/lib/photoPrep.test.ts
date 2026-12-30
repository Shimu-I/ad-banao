import { describe, expect, it } from "vitest";

import { LIMIT_BYTES, MAX_SIDE, prepareForUpload, type Decoded } from "./photoPrep";

const big = (n: number, name = "IMG_1.png") => new File([new Uint8Array(n)], name, { type: "image/png" });

function decoder(width: number, height: number, sizes: number[]) {
  const asked: { w: number; h: number; q: number[] } = { w: 0, h: 0, q: [] };
  const decode = async (): Promise<Decoded> => ({
    width,
    height,
    draw: async (w, h) => {
      asked.w = w;
      asked.h = h;
      return async (q) => {
        asked.q.push(q);
        return new Blob([new Uint8Array(sizes[asked.q.length - 1] ?? 1)]);
      };
    },
  });
  return { decode, asked };
}

describe("prepareForUpload", () => {
  it("sends a photo that already fits exactly as it is", async () => {
    const file = big(1000);
    expect(
      await prepareForUpload(file, async () => {
        throw new Error("must not decode");
      }),
    ).toBe(file);
  });

  it("sends a mid-size photo with few pixels exactly as it is", async () => {
    const file = big(3 * 1024 * 1024);
    const { decode } = decoder(5040, 3360, [1000]);
    expect(await prepareForUpload(file, decode)).toBe(file);
  });

  it("shrinks a photo with too many pixels even when its bytes fit", async () => {
    const { decode, asked } = decoder(8000, 6000, [1000]);
    const out = await prepareForUpload(big(5 * 1024 * 1024), decode);
    expect(out.type).toBe("image/jpeg");
    expect([asked.w, asked.h]).toEqual([MAX_SIDE, 3000]);
  });

  it("shrinks a big photo to a JPEG copy with the same shape", async () => {
    const { decode, asked } = decoder(6000, 4000, [1000]);
    const out = await prepareForUpload(big(LIMIT_BYTES + 1), decode);
    expect(out.type).toBe("image/jpeg");
    expect(out.name).toBe("IMG_1.jpg");
    expect([asked.w, asked.h]).toEqual([MAX_SIDE, 2667]);
  });

  it("lowers the quality until it fits", async () => {
    const { decode, asked } = decoder(3000, 3000, [LIMIT_BYTES + 5, LIMIT_BYTES + 1, 1000]);
    const out = await prepareForUpload(big(LIMIT_BYTES + 1), decode);
    expect(asked.q).toEqual([0.95, 0.9, 0.85]);
    expect(out.size).toBe(1000);
  });

  it("does not enlarge a small picture", async () => {
    const { decode, asked } = decoder(1200, 900, [1000]);
    await prepareForUpload(big(LIMIT_BYTES + 1), decode);
    expect([asked.w, asked.h]).toEqual([1200, 900]);
  });

  it("falls back to the original if the photo cannot be read", async () => {
    const file = big(LIMIT_BYTES + 1);
    expect(
      await prepareForUpload(file, async () => {
        throw new Error("bad");
      }),
    ).toBe(file);
  });
});
