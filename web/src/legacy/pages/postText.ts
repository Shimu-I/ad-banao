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
  { id: "facebook", label: "Facebook" },
  { id: "instagram", label: "Instagram" },
  { id: "whatsapp", label: "WhatsApp" },
  { id: "short", label: "Short" },
] as const;
export type PlatformId = (typeof PLATFORMS)[number]["id"];

const WORDS: Record<"en" | "bn", Record<string, string>> = {
  en: {
    need: "Looking for {n}? We've got you covered! ❤️",
    name: "Product Name",
    price: "Price",
    avail: "Available",
    love: "Why you'll love it",
    delivery: "Delivery",
    deliveryDefault: "Available all over Bangladesh.",
    order: "Order Now",
    orderDefault: "Inbox us to place your order!",
    limited: "Limited stock available. Don't miss out!",
  },
  bn: {
    need: "{n} খুঁজছেন? আমাদের কাছেই পাবেন! ❤️",
    name: "পণ্যের নাম",
    price: "দাম",
    avail: "পাওয়া যাচ্ছে",
    love: "কেন পছন্দ করবেন",
    delivery: "ডেলিভারি",
    deliveryDefault: "সারা বাংলাদেশে ডেলিভারি।",
    order: "অর্ডার করুন",
    orderDefault: "ইনবক্স করে অর্ডার করুন!",
    limited: "স্টক সীমিত। মিস করবেন না!",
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

export function buildPost(platform: PlatformId, f: PostFacts): string {
  const w = WORDS[f.lang];
  const features = f.features.map((x) => x.trim()).filter(Boolean).slice(0, 5);
  const love = features.length ? features : f.description.trim() ? [f.description.trim()] : [];
  const lines: string[] = [];

  if (platform === "short") {
    const base = `${f.headline || f.name} - ${priceText(f)}. ${w.order}: ${f.order.trim() || w.orderDefault}`;
    const t = tags(f, ["#ShopNow"]).slice(0, 2).join(" ");
    const out = `${base} ${t}`.trim();
    return out.length <= 280 ? out : out.slice(0, 277) + "...";
  }

  const bold = (s: string) => (platform === "whatsapp" ? `*${s}*` : s);
  if (f.headline) lines.push(platform === "whatsapp" ? `🔥 *${f.headline}* 🔥` : `🔥 ${f.headline} 🔥`);
  lines.push(w.need.replace("{n}", f.name), "");
  lines.push(`✨ ${bold(w.name)}: ${f.name}`);
  lines.push(`💰 ${bold(w.price)}: ${priceText(f)}`);
  if (f.variations.trim()) lines.push(`🎨 ${bold(w.avail)}: ${f.variations.trim()}`);
  if (love.length) {
    lines.push(`🌟 ${bold(w.love)}:`);
    love.forEach((x) => lines.push(`✅ ${x}`));
  }
  lines.push(`🚚 ${bold(w.delivery)}: ${f.delivery.trim() || w.deliveryDefault}`);
  lines.push(`📩 ${bold(w.order)}: ${f.order.trim() || w.orderDefault}`);
  lines.push(`⏳ ${w.limited}`, "");
  const extra = platform === "instagram" ? ["#OnlineShoppingBD", "#BestDeal", "#ShopNow", "#BangladeshShopping", "#InstaShop", "#NewArrival"] : ["#OnlineShoppingBD", "#BestDeal", "#ShopNow", "#BangladeshShopping"];
  lines.push(tags(f, extra).join(" "));
  return lines.join("\n");
}
