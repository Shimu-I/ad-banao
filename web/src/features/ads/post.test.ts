import { describe, expect, it } from "vitest";

import type { Product } from "@/features/products";

import { postOf } from "./post";
import { AD, OIL } from "./testing/records";

const product = OIL as unknown as Product;

describe("the post text of a saved ad", () => {
  it("[UT-WEB-032] is the person's own text for the platform they wrote it for, and ours for the others", () => {
    const ad = { ...AD, post: { texts: { whatsapp: "My words" }, info: { delivery: "Dhaka only" } } };
    expect(postOf(ad, product, "Shonar Gram", "whatsapp")).toBe("My words");
    const other = postOf(ad, product, "Shonar Gram", "facebook");
    expect(other).toContain("Dhaka only");
    expect(other).toContain("৳1,285 / 500 g");
    expect(other).toContain("#ShonarGram");
  });

  it("[UT-WEB-032] uses the ad's description only when it says more than the facts", () => {
    const ad = { ...AD, description: "Fresh from the mill." };
    expect(postOf(ad, product, "", "facebook")).not.toContain("Fresh from the mill.");
    expect(postOf({ ...ad, copy_source: "groq" }, product, "", "facebook")).toContain("Fresh from the mill.");
  });

  it("[UT-WEB-032] follows the language of the ad", () => {
    expect(postOf({ ...AD, language: "bn" }, product, "", "facebook")).toContain("৳১,২৮৫");
  });
});
