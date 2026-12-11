import { describe, expect, it } from "vitest";
import { buildPost, hashtag, type PostFacts } from "./postText";

const facts: PostFacts = {
  headline: "Pure mustard oil",
  name: "Mustard oil",
  price: "৳285",
  unit: "500 g",
  features: ["Cold pressed", "No additives"],
  variations: "500 g, 1 L",
  delivery: "",
  order: "",
  brand: "Shonar Gram",
  description: "",
  lang: "en",
};

describe("hashtag", () => {
  it("joins words and drops symbols", () => {
    expect(hashtag("pure mustard-oil!")).toBe("#PureMustardOil");
    expect(hashtag("!!")).toBe("");
  });
});

describe("buildPost", () => {
  it("follows the Facebook format with the user's details", () => {
    const t = buildPost("facebook", facts);
    expect(t).toContain("🔥 Pure mustard oil 🔥");
    expect(t).toContain("✨ Product Name: Mustard oil");
    expect(t).toContain("💰 Price: ৳285 / 500 g");
    expect(t).toContain("🎨 Available: 500 g, 1 L");
    expect(t).toContain("✅ Cold pressed");
    expect(t).toContain("🚚 Delivery: Available all over Bangladesh.");
    expect(t).toContain("#MustardOil");
    expect(t).toContain("#ShonarGram");
  });

  it("leaves out the lines the user gave nothing for", () => {
    const t = buildPost("facebook", { ...facts, variations: "", features: [] });
    expect(t).not.toContain("Available:");
    expect(t).not.toContain("Why you'll love it");
  });

  it("uses the description when there are no features", () => {
    expect(buildPost("facebook", { ...facts, features: [], description: "Fresh and pure." })).toContain("✅ Fresh and pure.");
  });

  it("makes a short one that fits 280 characters", () => {
    expect(buildPost("short", { ...facts, headline: "x".repeat(400) }).length).toBeLessThanOrEqual(280);
  });

  it("uses bold stars on WhatsApp and Bangla labels in Bangla", () => {
    expect(buildPost("whatsapp", facts)).toContain("*Price*");
    expect(buildPost("facebook", { ...facts, lang: "bn" })).toContain("দাম");
  });
});
