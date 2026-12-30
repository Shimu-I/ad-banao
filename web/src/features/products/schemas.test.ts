import { describe, expect, it } from "vitest";

import { longest } from "@/shared/testing/contract";

import { productBody, productSchema, readPrice } from "./schemas";

const FORM = {
  brand_id: "3",
  name: " Mustard oil ",
  price: "1,285.50",
  original_price: "",
  currency: "BDT" as const,
  unit: "500 g",
  description: "",
  key_features: "Cold pressed\n\n  No additives \n",
  allowed_claims: "",
};

/** The messages of a refused form, by field. */
function problems(change: Partial<Record<keyof typeof FORM, string>>): Record<string, string> {
  const { error } = productSchema.safeParse({ ...FORM, ...change });
  return Object.fromEntries((error?.issues ?? []).map(({ path, message }) => [path.join("."), message]));
}

describe("the price a seller types", () => {
  it.each([
    ["285", 285],
    ["1,299", 1299],
    ["1,00,000", 100000],
    ["285.50", 285.5],
    [".5", 0.5],
    ["১,২৯৯", 1299],
  ])("[UT-WEB-028] reads %s", (typed, amount) => {
    expect(readPrice(typed)).toBe(amount);
  });

  it.each(["", "abc", "12,99", "285.505", "from 200", "-5", "1 000"])(
    "[UT-WEB-028] does not guess what %j means",
    (typed) => {
      expect(readPrice(typed)).toBeNull();
    },
  );
});

describe("the product form", () => {
  it("[UT-WEB-028] sends the price as it was typed, one entry per line, and null for what is empty", () => {
    expect(productBody(productSchema.parse(FORM))).toEqual({
      name: "Mustard oil",
      price: "1,285.50",
      original_price: null,
      currency: "BDT",
      unit: "500 g",
      description: null,
      key_features: ["Cold pressed", "No additives"],
      allowed_claims: [],
    });
  });

  it("[UT-WEB-028] needs a brand and a name; the price can wait", () => {
    expect(problems({ brand_id: "", name: "  ", price: "" })).toEqual({
      brand_id: "products.ebrand",
      name: "products.ename",
    });
  });

  it("[UT-WEB-028] refuses prices that cannot be right", () => {
    expect(problems({ price: "12,99" })).toEqual({ price: "products.eprice" });
    expect(problems({ price: "0" })).toEqual({ price: "products.eprice" });
    expect(problems({ price: "10000000000" })).toEqual({ price: "products.eprice" });
    expect(problems({ price: "300", original_price: "300" })).toEqual({ original_price: "products.epair" });
    expect(problems({ price: "300", original_price: "350" })).toEqual({});
  });

  it("[UT-WEB-028] refuses lists that are too long", () => {
    const rows = (count: number, length = 5) => Array.from({ length: count }, () => "x".repeat(length)).join("\n");
    expect(problems({ key_features: rows(20) })).toEqual({});
    expect(problems({ key_features: rows(21) })).toEqual({ key_features: "products.efeatures" });
    expect(problems({ key_features: rows(1, 201) })).toEqual({ key_features: "products.efeatures" });
    expect(problems({ allowed_claims: rows(51) })).toEqual({ allowed_claims: "products.eclaims" });
  });
});

describe("the limits of the forms", () => {
  it.each([
    ["ProductCreate", "name", 300],
    ["ProductCreate", "description", 5000],
  ])("[UT-WEB-028] %s.%s is as long as the API allows", (schema, field, limit) => {
    expect(longest(schema, field)).toBe(limit);
    expect(problems({ [field]: "x".repeat(limit) })).toEqual({});
    expect(Object.keys(problems({ [field]: "x".repeat(limit + 1) }))).toEqual([field]);
  });
});
