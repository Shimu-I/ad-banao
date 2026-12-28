import type { Product } from "@/features/products";
import { formatPrice } from "@/shared/lib/money";

import type { Ad } from "./api";
import { buildPost, type PlatformId } from "./postText";

/** What the editor saved with an ad for its post. */
interface SavedPost {
  /** The texts the person wrote or changed, by platform. */
  texts?: Partial<Record<string, string>>;
  /** The details the other texts are written from. */
  info?: Partial<Record<string, string>>;
}

/** The text to post with an ad: the person's own for this platform, else one written from the product's facts. */
export function postOf(ad: Ad, product: Product, brand: string, platform: PlatformId): string {
  const { texts = {}, info = {} } = (ad.post ?? {}) as SavedPost;
  const lang = ad.language === "bn" ? "bn" : "en";
  return (
    texts[platform] ??
    buildPost(platform, {
      headline: ad.headline ?? "",
      name: product.name,
      price: product.price === null ? "" : formatPrice(product.price, product.currency, lang),
      unit: product.unit ?? "",
      features: product.key_features,
      variations: info.variations ?? "",
      delivery: info.delivery ?? "",
      order: info.order ?? "",
      brand,
      description: ad.copy_source === "basic" ? "" : (ad.description ?? ""), // the basic text only repeats the facts
      lang,
    })
  );
}
