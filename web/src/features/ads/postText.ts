/** The text to post next to the ad, written from everything the user entered. Pure functions, no page needed. */

export type PostFacts = {
  headline: string;
  name: string;
  price: string; // already with its currency symbol, like "৳285"
  unit: string;
  features: string[];
  variations: string; // colours, sizes
  delivery: string;
  order: string; // how to order
  brand: string;
  description: string; // the AI or user description, used when there are no features
  lang: "en" | "bn";
};

export const PLATFORMS = [
  { id: "facebook", label: "Facebook", hint: "Detailed product-selling caption" },
  { id: "whatsapp", label: "WhatsApp", hint: "Short, direct selling message" },
  { id: "fbreels", label: "Facebook Reels", hint: "Engaging product-image caption" },
  { id: "igreels", label: "Instagram Reels", hint: "Attractive, lifestyle-style caption" },
] as const;
export type PlatformId = (typeof PLATFORMS)[number]["id"];

const WORDS: Record<"en" | "bn", Record<string, string>> = {
  en: {
    need: "Looking for {n}? We've got just what you need! ❤️",
    details: "Product Details",
    price: "Price",
    only: "Only",
    avail: "Available",
    love: "Why you'll love it",
    delivery: "Delivery",
    deliveryDefault: "Available all over Bangladesh.",
    igDelivery: "Delivery available all over Bangladesh.",
    order: "Order Now",
    orderDefault: "Inbox us to place your order!",
    waNext: "Your next favorite is here! ❤️",
    waOrder: "Interested? Message us to order!",
    waEnd: "❤️ Get yours today!",
    rSpecial: "❤️ Something special for you!",
    rIntro: "Introducing",
    rOrder: "Inbox us today to order yours!",
    igMeet: "✨ Meet your new favorite! ❤️",
    igOrder: "🛍️ DM us to order!",
    igSave: "Save this post for later! ❤️",
  },
  bn: {
    need: "{n} খুঁজছেন? যা দরকার ঠিক তাই আমাদের কাছে আছে! ❤️",
    details: "পণ্যের বিবরণ",
    price: "দাম",
    only: "মাত্র",
    avail: "পাওয়া যাচ্ছে",
    love: "কেন পছন্দ করবেন",
    delivery: "ডেলিভারি",
    deliveryDefault: "সারা বাংলাদেশে ডেলিভারি।",
    igDelivery: "সারা বাংলাদেশে ডেলিভারি পাওয়া যায়।",
    order: "অর্ডার করুন",
    orderDefault: "ইনবক্স করে অর্ডার করুন!",
    waNext: "আপনার নতুন প্রিয় পণ্য এসে গেছে! ❤️",
    waOrder: "আগ্রহী? অর্ডার করতে মেসেজ করুন!",
    waEnd: "❤️ আজই আপনারটি নিন!",
    rSpecial: "❤️ আপনার জন্য বিশেষ কিছু!",
    rIntro: "পরিচয় করিয়ে দিই",
    rOrder: "আজই ইনবক্স করে অর্ডার করুন!",
    igMeet: "✨ দেখুন আপনার নতুন প্রিয় পণ্য! ❤️",
    igOrder: "🛍️ অর্ডার করতে DM করুন!",
    igSave: "পরে দেখার জন্য পোস্টটি সেভ করে রাখুন! ❤️",
  },
};

/** "Pure mustard oil" -> "#PureMustardOil". Letters of any language and digits only. */
export function hashtag(text: string): string {
  const joined = text
    .split(/[^\p{L}\p{N}]+/u)
    .filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join("");
  return joined ? "#" + joined : "";
}

const tags = (f: PostFacts, extra: string[]) =>
  [hashtag(f.name), ...extra, hashtag(f.brand)].filter((t, i, all) => t && all.indexOf(t) === i);

const priceText = (f: PostFacts) => (f.unit ? `${f.price} / ${f.unit}` : f.price);

/** The first sentence of the description, for the one-line versions. */
const oneLine = (f: PostFacts) => {
  const d = f.description.trim().replace(/\s+/g, " ");
  const first = d.match(/^.*?[.!?।](\s|$)/);
  return (first ? first[0] : d).trim();
};

export function buildPost(platform: PlatformId, f: PostFacts): string {
  const w = WORDS[f.lang];
  const features = f.features.map((x) => x.trim()).filter(Boolean);
  const desc = f.description.trim();
  const blurb = oneLine(f) || (f.headline || "").trim();
  const delivery = f.delivery.trim() || w.deliveryDefault;
  const order = f.order.trim();
  const L: string[] = [];
  const list = (mark: string, n: number) => {
    L.push(...features.slice(0, n).map((x) => `${mark} ${x}`));
  };

  if (platform === "whatsapp") {
    L.push(`✨ ${f.name} ✨`, "", w.waNext, "");
    const one = oneLine(f) || (f.headline || "").trim();
    if (one) L.push(one, "");
    L.push(`💰 ${w.price}: ${priceText(f)}`);
    L.push(`🚚 ${w.delivery}: ${delivery}`, "");
    L.push(`📩 ${order || w.waOrder}`, "", w.waEnd);
    return L.join("\n");
  }

  if (platform === "fbreels") {
    L.push(w.rSpecial, "", `${w.rIntro} ${f.name} ✨`, "");
    if (blurb) L.push(blurb, "");
    if (features.length) {
      list("✔️", 2);
      L.push("");
    }
    L.push(`💰 ${w.only} ${priceText(f)}`, "");
    L.push(`🚚 ${delivery}`, "");
    L.push(`📩 ${order || w.rOrder}`, "");
    L.push(tags(f, ["#FacebookShopping", "#OnlineShoppingBD", "#BangladeshShop"]).join(" "));
    return L.join("\n");
  }

  if (platform === "igreels") {
    L.push(w.igMeet, "", f.name, "");
    if (blurb) L.push(blurb, "");
    if (features.length) {
      list("♡", 3);
      L.push("");
    }
    L.push(`💰 ${priceText(f)}`, "");
    L.push(`🚚 ${f.delivery.trim() || w.igDelivery}`, "");
    L.push(order || w.igOrder, "", w.igSave, "");
    L.push(tags(f, ["#InstaShopping", "#InstagramShop", "#BangladeshShopping"]).join(" "));
    return L.join("\n");
  }

  // Facebook: the detailed caption
  const same = (f.headline || "").trim().toLowerCase() === f.name.trim().toLowerCase();
  if (f.headline && !same) L.push(`🔥 ${f.name} – ${f.headline} 🔥`);
  else L.push(`🔥 ${f.name} 🔥`);
  L.push("", w.need.replace("{n}", f.name), "");
  if (desc) L.push(`✨ ${w.details}:`, desc, "");
  if (features.length) {
    L.push(`🌟 ${w.love}:`);
    list("✅", 3);
    L.push("");
  }
  L.push(`💰 ${w.price}: ${priceText(f)}`);
  if (f.variations.trim()) L.push(`🎨 ${w.avail}: ${f.variations.trim()}`);
  L.push(`🚚 ${w.delivery}: ${delivery}`, "");
  L.push(`📩 ${w.order}: ${order || w.orderDefault}`, "");
  L.push(tags(f, ["#OnlineShoppingBD", "#BangladeshShopping", "#ShopNow"]).join(" "));
  return L.join("\n");
}
