/* The ad editor's data: the pieces, and the rules that turn them into the layout the server keeps (and back). Sizes,
starting places, colour sets and backgrounds come from the server's render spec. Plain functions with no page in them, so they can be tested. */

import i18n from "@/shared/i18n";
import { currencyMark, digitsOf, formatPrice } from "@/shared/lib/money";
import { readPrice } from "@/shared/lib/price";

import type { components } from "@/shared/api/schema";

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
/** The text boxes under "Edit the words"; each is called `editor.word.<key>` in the locales. */
export const FIELDS = ["desc", "headline", "tagline", "button"];
/** The pieces an ad can have, besides added texts; each is called `editor.piece.<key>` in the locales. */
export const PIECES = ["photo", "logo", "badge", "headline", "tagline", "price", "button", "contact"];
/** The pieces that only an ad picked from suggestions can have. Their words come from the offer and the brand. */
export const isFixed = (k: string) => k === "badge" || k === "contact";
/** The pieces with a shape behind their words. */
export const isFilled = (k: string) => ["price", "button", "badge"].includes(k);

export const isText = (k: string) => ["headline", "tagline", "button"].includes(k) || k.startsWith("ex_");
export const isExtra = (k: string) => k.startsWith("ex_");

export const digits = digitsOf;

/** The price somebody typed as the finished ad shows it; while it is no price yet, just what was typed. */
export function showPrice(typed: string, currency: string, lang: Lang): string {
  const amount = readPrice(typed);
  return amount === null
    ? currencyMark(currency) + digitsOf(typed.trim(), lang)
    : formatPrice(String(amount), currency, lang);
}

/** How a suggested ad was designed; ads made in the editor have none. */
export type Look = Pick<components["schemas"]["AdDesign"], "archetype" | "playbook_version" | "colors" | "slots">;

const arrangementOf = (spec: RenderSpec, look: Look) =>
  spec.arrangements.find((one) => one.key === look.archetype && one.playbook_version === look.playbook_version);

/** The design of an ad, when the server still knows its arrangement. */
export const lookOf = (spec: RenderSpec, design: Look | null | undefined): Look | undefined =>
  design && arrangementOf(spec, design) ? design : undefined;

/** Whether the lines of the words are centred in their boxes. */
export const isCentred = (spec: RenderSpec, look: Look | undefined) =>
  (look && arrangementOf(spec, look)?.centred) ?? false;

/** The pieces in their starting places for one size, as the server's renderer has them. */
export function startPieces(spec: RenderSpec, size: Size, look?: Look): Pieces {
  const places = look && arrangementOf(spec, look)?.layouts[size];
  if (places)
    return Object.fromEntries(
      Object.entries(places)
        .filter(([k]) => look.slots.includes(k))
        .map(([k, { x, y, w, h, fs }]) => [k, { x, y, w, h: h ?? undefined, ...(fs ? { fs } : {}) }]),
    );
  const slots = spec.archetypes[0].layouts[size];
  return Object.fromEntries(
    Object.entries(slots).map(([k, { x, y, w, h, fs }]) => [
      k,
      k === "photo" ? { x, y, w, h: h ?? undefined } : { x, y, w: w || null, fs: fs ?? undefined },
    ]),
  );
}

/** The piece with letters of this size. A piece whose place has a height keeps its shape, as on the finished ad. */
export function withFontSize(piece: Piece, fs: number): Piece {
  return { ...piece, fs, ...(piece.h && piece.fs ? { h: (piece.h * fs) / piece.fs } : {}) };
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

/** A problem the page sees by itself, before the server checks the ad. */
export interface LocalCheck {
  id: string;
  s: "attn";
  t: string;
  r: string;
  fix?: boolean;
}
export function computeChecks(txt: Texts, claims: string[]): LocalCheck[] {
  const bad = findClaim(txt, claims);
  if (!bad) return [];
  const claim = bad.replace(/^./, (c) => c.toUpperCase());
  return [
    { id: "claim", s: "attn", t: i18n.t("editor.claim.found"), r: i18n.t("editor.claim.text", { claim }), fix: true },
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
      if ((txt[k] || "").trim())
        extras.push({
          id: k.slice(3, 23),
          text: (txt[k] || "").trim().slice(0, 200),
          x: e.x,
          y: e.y,
          w: e.w || 40,
          fs: e.fs,
          ...(e.color ? { color: e.color } : {}),
          ...(e.hidden ? { hidden: true } : {}),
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
    if (e.fill && isFilled(k)) o.fill = e.fill;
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
  PIECES.forEach((k) => {
    const o = Lo[k];
    if (!o || !(k in els)) return;
    const el = els[k];
    if (typeof o.fs === "number" && k !== "photo") el.h = withFontSize(el, o.fs).h;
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
      ...(x.hidden ? { hidden: true } : {}),
    };
    txt[k] = x.text as string;
  });
  return { panelOn: Lo.panel !== false, bgColor: (Lo.bg_color as string) || null };
}

/** The colour set with this key; the first one when the server no longer has it. */
export const templateOf = (spec: RenderSpec, key: string) =>
  spec.templates.find((template) => template.key === key) ?? spec.templates[0];

/** The standard colours of an ad: those of its design, else those of its colour set. */
export function coloursOf(spec: RenderSpec, { template, look }: { template: string; look?: Look }) {
  if (look) {
    const { background, text, accent, on_accent: onAccent } = look.colors;
    return { background, text, accent, onAccent };
  }
  const { background, text, accent } = templateOf(spec, template);
  return { background, text, accent, onAccent: background };
}

/** The standard colour of the words of a piece. A designed ad has no shape behind its price. */
export function inkOf(k: string, colours: ReturnType<typeof coloursOf>, look: Look | undefined): string {
  if (look && k === "price") return colours.accent;
  return isFilled(k) ? colours.onAccent : colours.text;
}

/** A length as CSS has it, in percent of the ad. */
export const percent = (value: number) => `${String(value)}%`;

/** How the page may scroll to something: at once for people who asked their system for less motion. */
export const smoothly = (): ScrollBehavior =>
  matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
