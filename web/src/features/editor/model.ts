/* The ad editor's data: the pieces, and the rules that turn them into the layout the server keeps (and back). Sizes,
starting places, colour sets and backgrounds come from the server's render spec. Plain functions with no page in them, so they can be tested. */

import type { AdSize, RenderSpec } from "./api";

export type Size = AdSize;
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

export const isText = (k: string) => ["headline", "tagline", "button"].includes(k) || k.startsWith("ex_");
export const isExtra = (k: string) => k.startsWith("ex_");

export const digits = (s: string, lang: Lang) => (lang === "bn" ? s.replace(/\d/g, (d) => "০১২৩৪৫৬৭৮৯"[+d]) : s);

/** The pieces in their starting places for one size, as the server's renderer has them. */
export function startPieces(spec: RenderSpec, size: Size): Pieces {
  const slots = spec.archetypes[0].layouts[size];
  return Object.fromEntries(
    Object.entries(slots).map(([k, { x, y, w, h, fs }]) => [
      k,
      k === "photo" ? { x, y, w, h: h ?? undefined } : { x, y, w: w || null, fs: fs ?? undefined },
    ]),
  );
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
  const Lo = layout as Partial<Record<string, Record<string, unknown>>> & {
    panel?: boolean;
    bg_color?: string;
    extras?: Array<Record<string, unknown>>;
  };
  Object.keys(PIECES).forEach((k) => {
    const o = Lo[k];
    if (!o || !(k in els)) return;
    const el = els[k];
    (["x", "y", "w", "h", "fs"] as const).forEach((f) => {
      if (
        typeof o[f] === "number" &&
        (f !== "w" || el.w != null || k === "photo") &&
        (f !== "h" || k === "photo") &&
        (f !== "fs" || k !== "photo")
      )
        el[f] = o[f];
    });
    if (o.color) el.color = o.color as string;
    if (o.fill) el.fill = o.fill as string;
    if (o.hidden) el.hidden = true;
    if (k === "photo")
      (["fx", "fy", "zoom"] as const).forEach((f) => {
        if (typeof o[f] === "number") el[f] = o[f];
      });
  });
  (Lo.extras || []).forEach((x, i) => {
    const k = "ex_" + ((x.id as string) || `s${String(i)}`);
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

/** The colour set with this key; the first one when the server no longer has it. */
export const templateOf = (spec: RenderSpec, key: string) =>
  spec.templates.find((template) => template.key === key) ?? spec.templates[0];

/** A length as CSS has it, in percent of the ad. */
export const percent = (value: number) => `${String(value)}%`;

/** How the page may scroll to something: at once for people who asked their system for less motion. */
export const smoothly = (): ScrollBehavior =>
  matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
