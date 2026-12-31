import { describe, expect, it } from "vitest";

import { formatPrice } from "./money";

// The same table as backend/tests/unit/test_price_format.py: the picture of the ad is drawn there.
const PRICES = [
  ["1000", "BDT", "en", "৳1,000"],
  ["1000.00", "BDT", "en", "৳1,000"],
  ["1000.5", "BDT", "en", "৳1,000.50"],
  ["1234567", "BDT", "en", "৳1,234,567"],
  ["5", "USD", "en", "$5"],
  ["5", "JPY", "en", "JPY 5"],
  ["1000", "BDT", "bn", "৳১,০০০"],
  ["1000.5", "BDT", "bn", "৳১,০০০.৫০"],
  ["1234567", "BDT", "bn", "৳১,২৩৪,৫৬৭"],
  ["5", "JPY", "bn", "JPY ৫"],
] as const;

describe("a price", () => {
  it("[UT-FMT-004] is written as the server writes it on the ad", () => {
    for (const [amount, currency, lang, text] of PRICES) expect(formatPrice(amount, currency, lang)).toBe(text);
  });
});
