/* The home page's sample ad: the examples, and the checks it runs on what the visitor types (all in the browser,
nothing is sent). Plain functions, so they can be tested. */

import type { Art } from "./art";

export const EXAMPLES: Record<string, { art: Art; name: string; price: number; feature: string }> = {
  fashion: { art: "panjabi", name: "Classic Panjabi", price: 1299, feature: "Premium Cotton" },
  food: { art: "cake", name: "Berry Cheesecake", price: 1450, feature: "Fresh Berries" },
  beauty: { art: "beauty", name: "Rose Body Lotion", price: 890, feature: "Gentle Daily Care" },
  tech: { art: "phones", name: "Studio Headphones", price: 4990, feature: "Noise Cancelling" },
};
export const ORDER = Object.keys(EXAMPLES);
export const PHOTOS: Record<Art, string> = {
  panjabi: "/assets/img/9646be80d5.jpg",
  cake: "/assets/img/472341ffd5.jpg",
  beauty: "/assets/img/485f188e20.jpg",
  phones: "/assets/img/60debb24c6.jpg",
};
export const OPOS: Record<Art, string> = { panjabi: "48% 50%", cake: "56% 50%", beauty: "50% 50%", phones: "52% 50%" };

export const CLAIMS = [
  /100\s?%/i,
  /১০০\s?%/,
  /guarantee[ds]?/i,
  /গ্যারান্টি/,
  /\bbest in\b/i,
  /world['’]?s (?:best|first|finest)/i,
  /\bno\.?\s?1\b|#1|\bnumber one\b/i,
  /cheapest/i,
  /miracle/i,
  /\bcures?\b/i,
  /risk[- ]free/i,
  /never fails?/i,
];
export const MISSPELL: Record<string, string> = {
  premuim: "premium",
  premiun: "premium",
  cotten: "cotton",
  cottan: "cotton",
  quailty: "quality",
  qualty: "quality",
  gaurantee: "guarantee",
  guarentee: "guarantee",
  definately: "definitely",
  recieve: "receive",
  delievery: "delivery",
  delivary: "delivery",
  discout: "discount",
  comfertable: "comfortable",
  comfotable: "comfortable",
  origional: "original",
  orginal: "original",
  beutiful: "beautiful",
  beautifull: "beautiful",
  handmaid: "handmade",
  leater: "leather",
  lether: "leather",
  fabrik: "fabric",
  collecton: "collection",
  availble: "available",
  avaliable: "available",
  exclusve: "exclusive",
  limted: "limited",
  stylis: "stylish",
  hanmade: "handmade",
  organc: "organic",
  chesecake: "cheesecake",
};
const BN_DIGITS = "০১২৩৪৫৬৭৮৯";

export const fmt = (n: number) => n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
export const bnDigits = (v: string | number) => String(v).replace(/\d/g, (d) => BN_DIGITS[+d]);

/** A price as typed ("1,299", "৳ 1299", "১২৯৯"), or NaN. */
export function parsePrice(s: string): number {
  const c = String(s)
    .replace(/[০-৯]/g, (d) => String(BN_DIGITS.indexOf(d)))
    .replace(/৳|tk\.?|[,\s]/gi, "");
  if (!/^(?:\d+(?:\.\d+)?|\.\d+)$/.test(c)) return Number.NaN;
  return Number(c);
}

/** What a check can offer to fix. */
export type Fix =
  | { kind: "price"; to: number }
  | { kind: "remove"; key: "name" | "feature"; w: string }
  | { kind: "spell"; key: "name" | "feature"; w: string; s: string };
export interface CheckItem {
  level: "ok" | "warn" | "err";
  msg: string;
  fix?: { label: string; do: Fix };
}

/**
 * The checks of the sample ad: price on the ad against the details, risky claims, and common English typos.
 * `t` gives the words in the visitor's language.
 */
export function runChecks(
  form: { name: string; price: string },
  ad: { name: string; feature: string; price: string },
  t: (k: string, v?: Record<string, string | number>) => string,
): { items: CheckItem[]; issues: CheckItem[] } {
  const items: CheckItem[] = [];
  if (!form.name.trim()) items.push({ level: "err", msg: t("c.name.none") });
  const formP = parsePrice(form.price);
  const adP = parsePrice(ad.price);
  const useForm = { label: t("c.price.fix", { form: fmt(formP || 0) }), do: { kind: "price", to: formP } as Fix };
  if (!(formP > 0)) items.push({ level: "err", msg: t("c.price.none") });
  else if (!(adP > 0)) items.push({ level: "err", msg: t("c.price.adbad"), fix: useForm });
  else if (adP !== formP)
    items.push({ level: "err", msg: t("c.price.bad", { ad: fmt(adP), form: fmt(formP) }), fix: useForm });
  else items.push({ level: "ok", msg: t("c.price.ok") });

  const claimItems: CheckItem[] = [];
  for (const key of ["name", "feature"] as const) {
    for (const re of CLAIMS) {
      const m = re.exec(ad[key]);
      if (m) {
        const w = m[0];
        claimItems.push({
          level: "warn",
          msg: t("c.claims.bad", { w }),
          fix: { label: t("c.claims.fix"), do: { kind: "remove", key, w } },
        });
      }
    }
  }
  items.push(...(claimItems.length ? claimItems : [{ level: "ok" as const, msg: t("c.claims.ok") }]));

  const spellItems: CheckItem[] = [];
  for (const key of ["name", "feature"] as const) {
    for (const m of ad[key].matchAll(/[A-Za-z]+/g)) {
      const w = m[0];
      const sug = Object.prototype.hasOwnProperty.call(MISSPELL, w.toLowerCase()) ? MISSPELL[w.toLowerCase()] : null;
      if (sug)
        spellItems.push({
          level: "err",
          msg: t("c.spell.bad", { w, s: sug }),
          fix: { label: t("c.spell.fix"), do: { kind: "spell", key, w, s: sug } },
        });
    }
  }
  items.push(...(spellItems.length ? spellItems : [{ level: "ok" as const, msg: t("c.spell.ok") }]));
  return { items, issues: items.filter((i) => i.level !== "ok") };
}

/** The text with a risky phrase taken out. */
export const removeWord = (text: string, w: string) =>
  text
    .replace(w, "")
    .replace(/\s{2,}/g, " ")
    .replace(/\s([.,!?])/g, "$1")
    .trim();

/** The text with a typo replaced, keeping a capital first letter. */
export function replaceWord(text: string, w: string, s: string): string {
  const fixed = /^[A-Z]/.test(w) ? s[0].toUpperCase() + s.slice(1) : s;
  return text.replace(new RegExp("\\b" + w + "\\b"), fixed);
}
