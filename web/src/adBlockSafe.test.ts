import { describe, expect, it } from "vitest";

// Ad blockers (EasyList, used by Brave, uBlock Origin and Adblock Plus) hide any element with these names,
// so a warning box or a list of saved ads that uses one of them vanishes a moment after it appears.
const HIDDEN_BY_AD_BLOCKERS = ["ad-box", "ad-body", "ad-card", "ad-grid"];

const sources = import.meta.glob("./**/*.{tsx,css}", { query: "?raw", import: "default", eager: true }) as Record<
  string,
  string
>;

describe("ad blocker safety", () => {
  it("[UT-WEB-003] uses no class or id that ad blockers hide", () => {
    const names = HIDDEN_BY_AD_BLOCKERS.join("|");
    const used = new RegExp(`(class(Name)?="([^"]* )?|\\bid="|^\\s*[.#])(${names})(?![\\w-])`, "m");
    expect(Object.keys(sources).length).toBeGreaterThan(10);
    expect(Object.keys(sources).filter((file) => used.test(sources[file]))).toEqual([]);
  });
});
