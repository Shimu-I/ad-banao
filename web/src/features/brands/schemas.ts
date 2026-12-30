import { z } from "zod";

import type { components } from "@/shared/api/schema";
import { readLines } from "@/shared/lib/lines";

import type { Brand, BrandBody } from "./api";

type Trait = components["schemas"]["BrandTrait"];
type TypePair = components["schemas"]["TypePairId"];

/** The most colours one list may hold; brands from before the profile can have this many. */
export const MAX_COLORS = 12;
/** The most colours the form lets a person pick in all: ads use the first five. */
export const MAX_PALETTE = 5;
/** The most traits of a brand. */
export const MAX_TRAITS = 3;
/** The words for a brand's character. */
export const TRAITS = [
  "friendly",
  "premium",
  "playful",
  "trustworthy",
  "traditional",
  "modern",
  "bold",
  "calm",
] as const satisfies readonly Trait[];
/** The font pairs of the playbook. */
export const TYPE_PAIRS = ["clear", "warm", "strong", "punchy", "light", "soft"] as const satisfies readonly TypePair[];

const colors = z.array(z.string().regex(/^#[0-9A-F]{6}$/)).max(MAX_COLORS);
const text = (length: number, message: string) => z.string().trim().max(length, message).default("");
const phrases = z
  .string()
  .refine((typed) => {
    const lines = readLines(typed);
    return lines.length <= 20 && lines.every((line) => line.length <= 100);
  }, "brands.ewords")
  .default("");

/**
 * The brand form, with the limits of the API's BrandCreate. The messages are locale keys: the form translates them, so
 * they follow the language switch. The lists of words have one entry per line.
 */
export const brandSchema = z
  .object({
    name: z.string().trim().min(1, "brands.ename").max(200, "brands.enameLong"),
    primary_colors: colors,
    secondary_colors: colors,
    tone_notes: z.string().trim().max(2000, "brands.etone"),
    vision: text(300, "brands.evision"),
    traits: z.array(z.enum(TRAITS)).max(MAX_TRAITS).default([]),
    style_text: text(500, "brands.estyle"),
    type_pair: z.enum(["", ...TYPE_PAIRS]).default(""),
    words_always: phrases,
    words_never: phrases,
    whatsapp: text(40, "brands.ewhatsapp"), // only the server knows every way to write a number
    page_name: text(100, "brands.epage"),
    delivery_area: text(200, "brands.edelivery"),
  })
  .refine(
    ({ words_always, words_never }) => {
      const wanted = new Set(readLines(words_always.toLowerCase()));
      return !readLines(words_never.toLowerCase()).some((phrase) => wanted.has(phrase));
    },
    { path: ["words_never"], error: "brands.eclash" },
  );

/** What the brand form holds. */
export type BrandForm = z.output<typeof brandSchema>;
/** The same while it is being filled in. */
export type BrandFormInput = z.input<typeof brandSchema>;

/** The form of a brand, or an empty one. */
export const brandForm = (brand: Brand | null): BrandForm => ({
  name: brand?.name ?? "",
  primary_colors: brand?.primary_colors ?? [],
  secondary_colors: brand?.secondary_colors ?? [],
  tone_notes: brand?.tone_notes ?? "",
  vision: brand?.vision ?? "",
  traits: brand?.traits ?? [],
  style_text: brand?.style_text ?? "",
  type_pair: brand?.type_pair ?? "",
  words_always: brand?.words_always.join("\n") ?? "",
  words_never: brand?.words_never.join("\n") ?? "",
  whatsapp: brand?.whatsapp ?? "",
  page_name: brand?.page_name ?? "",
  delivery_area: brand?.delivery_area ?? "",
});

const profile = (form: BrandForm) => ({
  vision: form.vision || null,
  traits: form.traits,
  style_text: form.style_text || null,
  type_pair: form.type_pair || null,
  words_always: readLines(form.words_always),
  words_never: readLines(form.words_never),
  whatsapp: form.whatsapp || null,
  page_name: form.page_name || null,
  delivery_area: form.delivery_area || null,
});

/**
 * What the form sends; an empty box clears the old value.
 *
 * @param saved - The form as it was last saved. The parts of its profile that are still the same are not sent, so they do not undo
 *   what somebody else changed meanwhile.
 */
export function brandBody(form: BrandForm, saved: BrandForm): BrandBody {
  const before = Object.entries(profile(saved)).map(([name, value]) => [name, JSON.stringify(value)]);
  const old = new Map(before as [string, string][]);
  const changed = Object.entries(profile(form)).filter(([name, value]) => old.get(name) !== JSON.stringify(value));
  return {
    name: form.name,
    primary_colors: form.primary_colors,
    secondary_colors: form.secondary_colors,
    tone_notes: form.tone_notes || null,
    ...Object.fromEntries(changed),
  };
}
