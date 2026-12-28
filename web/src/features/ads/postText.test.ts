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
  it("Facebook: the detailed caption with the user's details", () => {
    const t = buildPost("facebook", { ...facts, description: "Pure, cold pressed oil." });
    expect(t).toContain("🔥 Mustard oil – Pure mustard oil 🔥");
    expect(t).toContain("Looking for Mustard oil? We've got just what you need! ❤️");
    expect(t).toContain("✨ Product Details:\nPure, cold pressed oil.");
    expect(t).toContain("✅ Cold pressed");
    expect(t).toContain("💰 Price: ৳285 / 500 g");
    expect(t).toContain("🎨 Available: 500 g, 1 L");
    expect(t).toContain("🚚 Delivery: Available all over Bangladesh.");
    expect(t).toContain("📩 Order Now: Inbox us to place your order!");
    expect(t).toContain("#MustardOil #OnlineShoppingBD #BangladeshShopping #ShopNow #ShonarGram");
  });

  it("leaves out the lines the user gave nothing for", () => {
    const t = buildPost("facebook", { ...facts, variations: "", features: [], description: "" });
    expect(t).not.toContain("Available:");
    expect(t).not.toContain("Why you'll love it");
    expect(t).not.toContain("Product Details");
  });

  it("Facebook: does not repeat the name when the headline is the same", () => {
    expect(buildPost("facebook", { ...facts, headline: "mustard OIL" })).toContain("🔥 Mustard oil 🔥");
  });

  it("WhatsApp: short and direct, no hashtags", () => {
    const t = buildPost("whatsapp", { ...facts, description: "Pure oil. Cold pressed and fresh." });
    expect(t.startsWith("✨ Mustard oil ✨\n\nYour next favorite is here! ❤️")).toBe(true);
    expect(t).toContain("Pure oil.");
    expect(t).not.toContain("Cold pressed and fresh.");
    expect(t).toContain("📩 Interested? Message us to order!");
    expect(t).toContain("❤️ Get yours today!");
    expect(t).not.toContain("#");
  });

  it("Facebook Reels: two features and its own hashtags", () => {
    const t = buildPost("fbreels", { ...facts, features: ["A", "B", "C"] });
    expect(t).toContain("Introducing Mustard oil ✨");
    expect(t).toContain("✔️ A");
    expect(t).toContain("✔️ B");
    expect(t).not.toContain("✔️ C");
    expect(t).toContain("💰 Only ৳285 / 500 g");
    expect(t).toContain("#FacebookShopping");
  });

  it("Instagram Reels: three features, DM line and save line", () => {
    const t = buildPost("igreels", { ...facts, features: ["A", "B", "C", "D"] });
    expect(t).toContain("✨ Meet your new favorite! ❤️");
    expect(t).toContain("♡ C");
    expect(t).not.toContain("♡ D");
    expect(t).toContain("🛍️ DM us to order!");
    expect(t).toContain("Save this post for later! ❤️");
    expect(t).toContain("#InstaShopping #InstagramShop");
  });

  it("uses what the user typed for delivery and ordering", () => {
    const t = buildPost("facebook", { ...facts, delivery: "Dhaka 2 days", order: "Call 017..." });
    expect(t).toContain("🚚 Delivery: Dhaka 2 days");
    expect(t).toContain("📩 Order Now: Call 017...");
  });

  it("writes the labels in Bangla", () => {
    expect(buildPost("facebook", { ...facts, lang: "bn" })).toContain("দাম");
    expect(buildPost("whatsapp", { ...facts, lang: "bn" })).toContain("দাম");
  });
});
