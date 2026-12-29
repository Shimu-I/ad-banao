import { describe, expect, it } from "vitest";

import { adDemoReducer, demoOf, looksRight, missingDetail, parsePrice, stepReached } from "./adDemo";

const start = demoOf("fashion");

describe("the sample ad", () => {
  it("[UT-WEB-019] reads a price as people type it, in both kinds of digits", () => {
    expect(["1299", "1,299", "৳ 1,299", "tk. 1299", "১২৯৯", " 1299.0 "].map(parsePrice)).toEqual(
      Array.from({ length: 6 }, () => 1299),
    );
    for (const text of ["", "৳—", "about 5", "1.2.3", "-5"]) expect(parsePrice(text), text).toBeNaN();
  });

  it("[UT-WEB-019] keeps the price box, the slider and the price tag together", () => {
    const typed = adDemoReducer(start, { type: "adPrice", value: "১৫৫০" });
    expect(typed).toMatchObject({ priceTag: "৳1,550", slider: { value: 1550, max: 1800 } });
    const slid = adDemoReducer(typed, { type: "slide", value: 999 });
    expect(slid).toMatchObject({ adPrice: "999", priceTag: "৳999", slider: { value: 999, max: 1800 } });
    const onTheAd = adDemoReducer(slid, { type: "priceTag", value: "৳2,000" });
    expect(onTheAd).toMatchObject({ adPrice: "2000", slider: { value: 2000, max: 2300 } });
  });

  it("[UT-WEB-019] does not guess a price it cannot read", () => {
    expect(adDemoReducer(start, { type: "adPrice", value: "abc" })).toMatchObject({
      priceTag: "৳—",
      slider: start.slider,
    });
    expect(adDemoReducer(start, { type: "priceTag", value: "free" })).toMatchObject({ adPrice: "1299" });
  });

  it("[UT-WEB-019] finds a wrong price, a risky claim and a common typo", () => {
    expect(looksRight(start)).toBe(true);
    expect(looksRight(adDemoReducer(start, { type: "adPrice", value: "999" }))).toBe(false);
    for (const value of ["100% cotton", "Guaranteed", "World's best", "No. 1 choice", "Premuim Cotton"])
      expect(looksRight(adDemoReducer(start, { type: "feature", value })), value).toBe(false);
  });

  it("[UT-WEB-019] follows the steps of the workflow, and every change asks for a new check", () => {
    expect(stepReached(start)).toBe(2);
    const checked = adDemoReducer(adDemoReducer(start, { type: "generate" }), { type: "generated" });
    expect(stepReached(checked)).toBe(3);
    expect(stepReached(adDemoReducer(checked, { type: "feature", value: "Soft Cotton" }))).toBe(2);
    const nameless = adDemoReducer(checked, { type: "name", value: "  " });
    expect([missingDetail(nameless), stepReached(nameless)]).toEqual(["name", 0]);
    expect(missingDetail(adDemoReducer(start, { type: "price", value: "0" }))).toBe("price");
  });
});
