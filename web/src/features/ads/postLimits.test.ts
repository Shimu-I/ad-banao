import { describe, expect, it } from "vitest";

import { buildPost, hashtag, PLATFORMS, type PostFacts } from "./postText";

const facts: PostFacts = {
  headline: "Pure mustard oil",
  name: "Mustard oil",
  price: "৳1,000",
  unit: "1 L",
  features: ["Cold pressed", "No additives", "Made in small batches every single week"],
  variations: "500 g, 1 L",
  delivery: "",
  order: "",
  brand: "Shonar Gram",
  description: "Pure, cold pressed oil.",
  lang: "en",
};
const words = (length: number) => "sweet ".repeat(length).slice(0, length).trim();
const LANGUAGES = ["en", "bn"] as const;

/** Every text at the longest the forms accept. */
const longest: PostFacts = {
  ...facts,
  headline: words(60),
  name: words(300),
  price: "৳9,999,999,999.99",
  unit: words(50),
  features: Array.from({ length: 20 }, () => words(200)),
  variations: words(300),
  delivery: words(300),
  order: words(300),
  brand: words(200),
  description: words(600),
};

describe("the post text of each platform", () => {
  it("has its own words for Facebook, Instagram, a WhatsApp status and both Reels", () => {
    expect(PLATFORMS.map(({ id }) => id)).toEqual(["facebook", "instagram", "whatsapp", "fbreels", "igreels"]);
    for (const lang of LANGUAGES) {
      const texts = PLATFORMS.map(({ id }) => buildPost(id, { ...facts, lang }));
      expect(new Set(texts).size).toBe(PLATFORMS.length);
      for (const text of texts) {
        expect(text).toContain("৳1,000 / 1 L");
        expect(text).not.toMatch(/\n{3}|\n$|undefined/);
      }
    }
  });

  it("fits the platform, and never cuts the name or the price", () => {
    expect(Object.fromEntries(PLATFORMS.map(({ id, limit }) => [id, limit]))).toEqual({
      facebook: 3000, // what we can store; Facebook takes far more
      instagram: 2200,
      whatsapp: 700,
      fbreels: 2200,
      igreels: 2200,
    });
    for (const lang of LANGUAGES)
      for (const { id, limit } of PLATFORMS) {
        const text = buildPost(id, { ...longest, lang });
        expect(text.length, `${id} ${lang}`).toBeLessThanOrEqual(limit);
        expect(text).toContain(longest.name);
        expect(text).toContain(`${longest.price} / ${longest.unit}`);
      }
  });

  it("shortens the description before what the seller says about ordering", () => {
    const order = "Call 01711-223344 between ten and six";
    const text = buildPost("whatsapp", { ...facts, order, description: words(600) });
    expect(text).toContain(order);
    expect(text).toContain("…");
    expect(text.length).toBeLessThanOrEqual(700);
  });

  it("takes its hashtags from the product and the brand only", () => {
    const found = (id: (typeof PLATFORMS)[number]["id"], more: Partial<PostFacts> = {}) =>
      buildPost(id, { ...facts, ...more }).match(/#[\p{L}\p{M}\p{N}]+/gu) ?? [];
    expect(found("facebook")).toEqual(["#MustardOil", "#ShonarGram"]);
    for (const id of ["instagram", "fbreels", "igreels"] as const)
      expect(found(id)).toEqual(["#MustardOil", "#ShonarGram", "#ColdPressed", "#NoAdditives"]);
    expect(found("whatsapp")).toEqual([]);
    expect(found("facebook", { name: "!!", brand: "2024" })).toEqual([]);
  });

  it("[REG-044] keeps the vowel signs of Bangla words in a hashtag", () => {
    expect(hashtag("সরিষার তেল")).toBe("#সরিষারতেল");
  });

  it("promises no delivery that the seller did not write", () => {
    for (const lang of LANGUAGES)
      for (const { id } of PLATFORMS) {
        expect(buildPost(id, { ...facts, lang })).not.toMatch(/🚚|Bangladesh|বাংলাদেশ/);
        expect(buildPost(id, { ...facts, lang, delivery: "Dhaka only" })).toContain("Dhaka only");
      }
  });
});
