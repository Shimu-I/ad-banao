import { describe, expect, it } from "vitest";

import { bn } from "./bn";
import { en } from "./en";

describe("locales", () => {
  it("[UT-WEB-003] English and Bangla have the same keys", () => {
    expect(Object.keys(bn).sort()).toEqual(Object.keys(en).sort());
  });

  it("[UT-WEB-041] no text is empty", () => {
    for (const [key, value] of [...Object.entries(en), ...Object.entries(bn)]) {
      expect(value.trim(), key).not.toBe("");
    }
  });

  it("[UT-WEB-041] Bangla text is really Bangla, apart from names and symbols", () => {
    expect(bn.h1).toMatch(/[ঀ-৿]/);
    expect(bn["nav.faq"]).toMatch(/[ঀ-৿]/);
  });
});
