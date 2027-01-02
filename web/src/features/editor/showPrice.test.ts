import { describe, expect, it } from "vitest";

import { showPrice } from "./model";

describe("the price in the editor", () => {
  it("[UT-FMT-004] is written as on the finished ad, however it was typed", () => {
    for (const typed of ["1000", " 1,000 ", "1000.00", "১০০০"]) expect(showPrice(typed, "BDT", "en")).toBe("৳1,000");
    expect(showPrice("1000", "BDT", "bn")).toBe("৳১,০০০");
    expect(showPrice("1,25,000.5", "USD", "en")).toBe("$125,000.50");
  });

  it("[UT-FMT-004] stays as typed while it is not a price yet", () => {
    expect(showPrice("", "BDT", "en")).toBe("৳");
    expect(showPrice("12,", "BDT", "bn")).toBe("৳১২,");
  });
});
