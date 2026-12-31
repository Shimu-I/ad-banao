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

/** Where a text can be posted, and how many characters it may have there. */
export const PLATFORMS = [
  { id: "facebook", label: "Facebook", limit: 3000 }, // Facebook takes far more; this is what the API stores
  { id: "instagram", label: "Instagram", limit: 2200 },
  { id: "whatsapp", label: "WhatsApp", limit: 700 }, // a status
  { id: "fbreels", label: "Facebook Reels", limit: 2200 }, // Facebook takes more, but the same video often goes to both
  { id: "igreels", label: "Instagram Reels", limit: 2200 },
] as const;
export type PlatformId = (typeof PLATFORMS)[number]["id"];

/** How many characters a text may have on this platform. */
export const limitOf = (platform: PlatformId): number => PLATFORMS.find(({ id }) => id === platform)?.limit ?? 0;

const WORDS: Record<"en" | "bn", Record<string, string>> = {
  en: {
    need: "Looking for {n}? We've got just what you need! ❤️",
    details: "Product Details",
    price: "Price",
    only: "Only",
    avail: "Available",
    love: "Why you'll love it",
    delivery: "Delivery",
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

/** "Pure mustard oil" -> "#PureMustardOil". Letters of any language with their vowel signs, and digits. */
export function hashtag(text: string): string {
  const joined = text
    .split(/[^\p{L}\p{M}\p{N}]+/u)
    .filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join("");
  return joined ? "#" + joined : "";
}

const MAX_TAGS = 5;
const MAX_TAG = 40; // a longer one is a sentence nobody searches for
const MAX_TAG_WORDS = 3; // of a feature

/** Hashtags from the seller's own words only: the product, the brand and, where they help, short features. */
function tags(f: PostFacts, withFeatures = false): string {
  const short = withFeatures ? f.features.filter((x) => x.split(/\s+/).length <= MAX_TAG_WORDS) : [];
  const found = [f.name, f.brand, ...short].map(hashtag).filter((tag) => /\p{L}/u.test(tag) && tag.length <= MAX_TAG);
  return [...new Set(found)].slice(0, MAX_TAGS).join(" ");
}

const priceText = (f: PostFacts) => (f.unit ? `${f.price} / ${f.unit}` : f.price);

/** One line about the product: the first sentence of the description, else the headline. */
const blurb = (f: PostFacts) => {
  const d = f.description.replace(/\s+/g, " ");
  return (/^.*?[.!?।](?=\s|$)/.exec(d)?.[0] ?? d) || f.headline;
};

/** Paragraphs with an empty line between them. A line or paragraph without content is left out. */
const paragraphs = (...parts: (string | string[])[]) =>
  parts
    .map((part) => [part].flat().filter(Boolean).join("\n"))
    .filter(Boolean)
    .join("\n\n");

const list = (mark: string, items: string[], most: number) => items.slice(0, most).map((x) => `${mark} ${x}`);
/** A line that needs a fact; without the fact there is no line. */
const line = (before: string, fact: string) => (fact ? before + fact : "");

const TEMPLATES: Record<PlatformId, (f: PostFacts, w: Record<string, string>) => string> = {
  /** The detailed caption. */
  facebook: (f, w) => {
    const same = f.headline.toLowerCase() === f.name.toLowerCase();
    return paragraphs(
      f.headline && !same ? `🔥 ${f.name} – ${f.headline} 🔥` : `🔥 ${f.name} 🔥`,
      w.need.replace("{n}", () => f.name),
      f.description && [`✨ ${w.details}:`, f.description],
      f.features.length ? [`🌟 ${w.love}:`, ...list("✅", f.features, 3)] : "",
      [`💰 ${w.price}: ${priceText(f)}`, line(`🎨 ${w.avail}: `, f.variations), line(`🚚 ${w.delivery}: `, f.delivery)],
      `📩 ${w.order}: ${f.order || w.orderDefault}`,
      tags(f),
    );
  },
  /** The first line is what people see before "more", so it says what is sold. */
  instagram: (f, w) =>
    paragraphs(
      f.headline || f.name,
      f.description,
      [`✨ ${f.name}`, ...list("✔️", f.features, 5)],
      [`💰 ${w.price}: ${priceText(f)}`, line(`🎨 ${w.avail}: `, f.variations), line(`🚚 ${w.delivery}: `, f.delivery)],
      f.order || w.igOrder,
      tags(f, true),
    ),
  /** Short and direct, for a status. Hashtags do nothing there. */
  whatsapp: (f, w) =>
    paragraphs(
      `✨ ${f.name} ✨`,
      w.waNext,
      blurb(f),
      [`💰 ${w.price}: ${priceText(f)}`, line(`🚚 ${w.delivery}: `, f.delivery)],
      `📩 ${f.order || w.waOrder}`,
      w.waEnd,
    ),
  fbreels: (f, w) =>
    paragraphs(
      w.rSpecial,
      `${w.rIntro} ${f.name} ✨`,
      blurb(f),
      list("✔️", f.features, 2),
      `💰 ${w.only} ${priceText(f)}`,
      line("🚚 ", f.delivery),
      `📩 ${f.order || w.rOrder}`,
      tags(f, true),
    ),
  igreels: (f, w) =>
    paragraphs(
      w.igMeet,
      f.name,
      blurb(f),
      list("♡", f.features, 3),
      `💰 ${priceText(f)}`,
      line("🚚 ", f.delivery),
      f.order || w.igOrder,
      w.igSave,
      tags(f, true),
    ),
};

/** A text of at most `most` characters that ends after a whole word. */
function cut(text: string, most: number): string {
  if (text.length <= most) return text;
  const start = text.slice(0, most - 1);
  const space = start.lastIndexOf(" ");
  return `${(space > 0 ? start.slice(0, space) : start).trimEnd()}…`;
}

/** What gives way when a text is too long, one after the other. The name, the price and the unit never do. */
const SHORTER: ((f: PostFacts) => PostFacts)[] = [
  (f) => ({ ...f, description: cut(f.description, 200) }),
  (f) => ({ ...f, features: f.features.map((x) => cut(x, 80)) }),
  (f) => ({ ...f, description: "", features: [] }),
  (f) => ({ ...f, variations: cut(f.variations, 60), delivery: cut(f.delivery, 60), order: cut(f.order, 60) }),
];

/** The text for one platform, in the language of the ad and within the platform's length. */
export function buildPost(platform: PlatformId, facts: PostFacts): string {
  const write = (f: PostFacts) => TEMPLATES[platform](f, WORDS[f.lang]);
  let f: PostFacts = {
    ...facts,
    headline: facts.headline.trim(),
    name: facts.name.trim(),
    features: facts.features.map((x) => x.trim()).filter(Boolean),
    variations: facts.variations.trim(),
    delivery: facts.delivery.trim(),
    order: facts.order.trim(),
    description: facts.description.trim(),
  };
  for (const shorter of SHORTER) {
    if (write(f).length <= limitOf(platform)) break;
    f = shorter(f);
  }
  return write(f);
}
