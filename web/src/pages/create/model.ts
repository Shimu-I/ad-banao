/* The ad editor's data: sizes, starting places of the pieces, colour sets, and the rules that turn the editor's pieces
into the layout the server keeps (and back). Plain functions with no page in them, so they can be tested. */

import bgGingko from "@/legacy/pages/backgrounds/gingko-autumn.jpg";
import bgTeal from "@/legacy/pages/backgrounds/teal-wash.jpg";
import bgTricolour from "@/legacy/pages/backgrounds/tricolour-brush.jpg";
import bgGreenYellow from "@/legacy/pages/backgrounds/green-yellow-wash.jpg";

export type Size = "fb" | "ig" | "story" | "banner";
export type Lang = "en" | "bn";
export type Phase = "empty" | "generating" | "done";

/** One piece on the ad. Places and sizes are percentages of the ad; fs is the font size in cqw. */
export interface Piece {
  x: number;
  y: number;
  w?: number | null;
  h?: number;
  fs?: number;
  color?: string;
  fill?: string;
  hidden?: boolean;
  fx?: number;
  fy?: number;
  zoom?: number;
}
export type Pieces = Record<string, Piece>;
export type Texts = Record<string, string>;

export const SZ: Record<Size, { w: number; h: number; n: string }> = {
  fb: { w: 1200, h: 630, n: "Facebook post" },
  ig: { w: 1080, h: 1080, n: "Instagram square" },
  story: { w: 1080, h: 1920, n: "Instagram story" },
  banner: { w: 1200, h: 300, n: "Banner" },
};
type Place = {
  photo: number[];
  logo: number[];
  headline: number[];
  tagline: number[];
  price: number[];
  button: number[];
};
const L: Record<Size, Place> = {
  fb: {
    photo: [0, 0, 44, 100],
    logo: [50, 8],
    headline: [50, 22, 46],
    tagline: [50, 55, 46],
    price: [50, 70],
    button: [74, 74],
  },
  ig: {
    photo: [0, 0, 100, 56],
    logo: [6, 4],
    headline: [6, 60, 88],
    tagline: [6, 75, 88],
    price: [6, 85],
    button: [62, 86],
  },
  story: {
    photo: [0, 0, 100, 50],
    logo: [8, 3],
    headline: [8, 54, 84],
    tagline: [8, 69, 84],
    price: [8, 80],
    button: [8, 90],
  },
  banner: {
    photo: [0, 0, 24, 100],
    logo: [27, 10],
    headline: [27, 28, 42],
    tagline: [27, 64, 42],
    price: [74, 18],
    button: [74, 60],
  },
};
const S: Record<Size, Record<string, number>> = {
  fb: { logo: 2.4, headline: 4.2, tagline: 2.4, price: 3.4, button: 2.2 },
  ig: { logo: 3.4, headline: 6, tagline: 3.4, price: 5, button: 3.2 },
  story: { logo: 4, headline: 7.4, tagline: 4, price: 6, button: 4 },
  banner: { logo: 1.8, headline: 3, tagline: 1.8, price: 3, button: 1.8 },
};
export const TPL = [
  { n: "Forest", bg: "#1d4a37", fg: "#f6f0e4", ac: "#8cc9a2" },
  { n: "Cream", bg: "#f6f0e4", fg: "#12221b", ac: "#1d4a37" },
  { n: "Sunrise", bg: "#f4c95d", fg: "#3b2300", ac: "#b4440e" },
  { n: "Midnight", bg: "#101f2e", fg: "#f3f6fa", ac: "#6fb7ff" },
  { n: "Sage", bg: "#dcebe0", fg: "#12221b", ac: "#2f6b4f" },
];
export const UNSUP = ["best in bangladesh", "বাংলাদেশের সেরা", "number 1", "#1", "cheapest"];
export const SHORT: Record<Size, string> = { fb: "Facebook", ig: "Square", story: "Story", banner: "Banner" };
export const SYM: Record<string, string> = { BDT: "৳", USD: "$", EUR: "€", GBP: "£", INR: "₹" };
export const CURRENCIES = ["BDT", "USD", "EUR", "GBP", "INR"];
/** The text boxes under "Edit the words": key, label, and whether it is a multi-line box. */
export const FIELDS: Array<[string, string, boolean?]> = [
  ["desc", "Description", true],
  ["headline", "Headline"],
  ["tagline", "Tagline"],
  ["button", "Button text"],
];
export const PIECES: Record<string, string> = {
  photo: "Photo",
  logo: "Logo",
  headline: "Headline",
  tagline: "Tagline",
  price: "Price",
  button: "Button",
};
/** Backgrounds the user can choose; -1 means the plain colour of the chosen colour set. Nothing is picked for them. */
export const BGS = [
  { n: "Autumn leaves", k: "autumn-leaves", u: bgGingko },
  { n: "Teal wash", k: "teal-wash", u: bgTeal },
  { n: "Tricolour brush", k: "tricolour-brush", u: bgTricolour },
  { n: "Green and yellow", k: "green-yellow", u: bgGreenYellow },
];
export const MAX_UNDO = 10; // at most 10 steps back, and so at most 10 forward
export const MAX_EXTRAS = 6;

export const isText = (k: string) => ["headline", "tagline", "button"].includes(k) || k.startsWith("ex_");
export const isExtra = (k: string) => k.startsWith("ex_");

export const digits = (s: string, lang: Lang) =>
  lang === "bn" ? String(s).replace(/\d/g, (d) => "০১২৩৪৫৬৭৮৯"[+d]) : String(s);

/** The pieces in their starting places for one size. */
export function startPieces(size: Size): Pieces {
  const l = L[size],
    s = S[size];
  const els: Pieces = { photo: { x: l.photo[0], y: l.photo[1], w: l.photo[2], h: l.photo[3] } };
  (["logo", "headline", "tagline", "price", "button"] as const).forEach(
    (k) => (els[k] = { x: l[k][0], y: l[k][1], w: l[k][2] || null, fs: s[k] }),
  );
  return els;
}

/** The first risky phrase in the words that the user did not allow, if any. */
export function findClaim(txt: Texts, claims: string[]): string | undefined {
  const all = (txt.headline + " " + txt.tagline + " " + txt.desc).toLowerCase(),
    ok = claims.map((c) => c.toLowerCase());
  return UNSUP.find((u) => all.includes(u) && !ok.includes(u));
}

/** The words with every risky phrase taken out. */
export function stripClaims(txt: Texts): Texts {
  const re = new RegExp(
    "(" + UNSUP.map((u) => u.replace(/[.*+?^${}()|[\]\\#]/g, "\\$&")).join("|") + ")[:,.]?\\s*",
    "gi",
  );
  const out = { ...txt };
  ["headline", "tagline", "desc"].forEach((k) => {
    const v = (txt[k] || "").replace(re, "").trim();
    out[k] = v.charAt(0).toUpperCase() + v.slice(1);
  });
  return out;
}

export interface LocalCheck {
  id: string;
  s: "attn" | "pass" | "unk";
  t: string;
  r: string;
  fix?: boolean;
}
export function computeChecks(txt: Texts, claims: string[]): LocalCheck[] {
  const bad = findClaim(txt, claims),
    later = "Not checked yet. This check is built in a later step.";
  return [
    bad
      ? {
          id: "claim",
          s: "attn",
          t: "Risky claim found",
          r: `“${bad.replace(/^./, (c) => c.toUpperCase())}” is not in your allowed claims. Remove it or add it as an allowed claim.`,
          fix: true,
        }
      : {
          id: "claim",
          s: "pass",
          t: "Risky phrases",
          r: "No phrases like “best in Bangladesh”, “number 1” or “cheapest” were found.",
        },
    { id: "price", s: "unk", t: "Price matches", r: later },
    { id: "spell", s: "unk", t: "Text spelling", r: later },
    { id: "brand", s: "unk", t: "Brand colors and logo", r: later },
    { id: "photo", s: "unk", t: "Photo unchanged", r: later },
    { id: "ocr", s: "unk", t: "Text in the picture", r: later },
  ];
}

/** The placement the server keeps: percentages of the picture, the same units the editor uses. */
export function buildLayout(
  els: Pieces,
  txt: Texts,
  panelOn: boolean,
  bgColor: string | null,
): Record<string, unknown> {
  const extras: Array<Record<string, unknown>> = [];
  const out: Record<string, unknown> = { panel: panelOn, extras, ...(bgColor ? { bg_color: bgColor } : {}) };
  Object.entries(els).forEach(([k, e]) => {
    if (isExtra(k)) {
      if (!e.hidden && (txt[k] || "").trim())
        extras.push({
          id: k.slice(3, 23),
          text: (txt[k] || "").trim().slice(0, 200),
          x: e.x,
          y: e.y,
          w: e.w || 40,
          fs: e.fs,
          ...(e.color ? { color: e.color } : {}),
        });
      return;
    }
    const o: Record<string, unknown> =
      k === "photo"
        ? {
            x: e.x,
            y: e.y,
            w: e.w,
            h: e.h,
            ...(e.fx != null ? { fx: e.fx } : {}),
            ...(e.fy != null ? { fy: e.fy } : {}),
            ...((e.zoom ?? 0) > 1 ? { zoom: e.zoom } : {}),
          }
        : { x: e.x, y: e.y, fs: e.fs };
    if (k !== "photo" && e.w) o.w = e.w;
    if (e.color) o.color = e.color;
    if (e.fill && (k === "price" || k === "button")) o.fill = e.fill;
    if (e.hidden) o.hidden = true;
    out[k] = o;
  });
  return out;
}

/** Put a saved layout onto the pieces (changes els and txt). Returns the panel switch and the ad colour it holds. */
export function loadLayout(
  layout: Record<string, unknown> | null | undefined,
  els: Pieces,
  txt: Texts,
): { panelOn: boolean; bgColor: string | null } | null {
  if (!layout) return null;
  const Lo = layout as Record<string, Record<string, unknown> | undefined> & {
    panel?: boolean;
    bg_color?: string;
    extras?: Array<Record<string, unknown>>;
  };
  Object.keys(PIECES).forEach((k) => {
    const o = Lo[k] as Record<string, unknown> | undefined;
    const el = els[k];
    if (!o || !el) return;
    (["x", "y", "w", "h", "fs"] as const).forEach((f) => {
      if (
        typeof o[f] === "number" &&
        (f !== "w" || el.w != null || k === "photo") &&
        (f !== "h" || k === "photo") &&
        (f !== "fs" || k !== "photo")
      )
        el[f] = o[f] as number;
    });
    if (o.color) el.color = o.color as string;
    if (o.fill) el.fill = o.fill as string;
    if (o.hidden) el.hidden = true;
    if (k === "photo")
      (["fx", "fy", "zoom"] as const).forEach((f) => {
        if (typeof o[f] === "number") el[f] = o[f] as number;
      });
  });
  (Lo.extras || []).forEach((x, i) => {
    const k = "ex_" + ((x.id as string) || "s" + i);
    els[k] = {
      x: x.x as number,
      y: x.y as number,
      w: x.w as number,
      fs: x.fs as number,
      ...(x.color ? { color: x.color as string } : {}),
    };
    txt[k] = x.text as string;
  });
  return { panelOn: Lo.panel !== false, bgColor: (Lo.bg_color as string) || null };
}
