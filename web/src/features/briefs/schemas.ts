import { z } from "zod";

import type { Product } from "@/features/products";
import type { components } from "@/shared/api/schema";
import { readLines } from "@/shared/lib/lines";
import { isDiscount, plainAmount, readPrice, typedPrice } from "@/shared/lib/price";

import type { Audience, AudienceBody, Brief, BriefBody, BriefDraft } from "./api";

type Schemas = components["schemas"];

/** What an ad can have to do, in the order of the list. */
export const GOALS = [
  "sell_now",
  "offer",
  "launch",
  "awareness",
  "messages",
  "restock",
] as const satisfies Schemas["GoalId"][];
/** The ready-made groups of buyers. */
export const SEGMENTS = [
  "young_professionals",
  "urban_gen_z",
  "family_shoppers",
  "town_and_rural",
  "premium_buyers",
  "festive_shoppers",
  "expat_bangladeshis",
] as const satisfies Schemas["SegmentId"][];
/** The festivals and seasons. */
export const OCCASIONS = [
  "eid",
  "pohela_boishakh",
  "victory_day",
  "winter",
  "wedding",
  "back_to_school",
] as const satisfies Schemas["OccasionId"][];
/** The languages of an ad, each by its own name. */
export const LANGUAGES = { bn: "বাংলা", en: "English" } as const satisfies Record<Schemas["Language"], string>;
/** The formats of an ad. */
export const SIZES = ["fb", "ig", "story", "banner"] as const satisfies Schemas["AdSize"][];
/** Whom an audience is mostly made of. */
export const GENDERS = ["any", "women", "men"] as const satisfies Schemas["GenderFocus"][];
/** Where an audience lives. */
export const PLACES = [
  "major_city",
  "other_city",
  "town",
  "rural",
  "abroad",
] as const satisfies Schemas["LocationType"][];
/** How easily an audience reads. */
export const READING_LEVELS = ["simple", "everyday", "professional"] as const satisfies Schemas["ReadingLevel"][];
/** What an audience usually spends. */
export const SPENDING = ["budget", "mid", "premium"] as const satisfies Schemas["SpendingLevel"][];

const LANGUAGE_CODES = ["bn", "en"] as const satisfies Schemas["Language"][];
const MIN_AGE = 13;
const MAX_AGE = 100;
const today = () => new Date().toISOString().slice(0, 10); // the UTC day, as the API counts

/**
 * The brief form, with the limits of the API's BriefCreate. The messages are locale keys.
 *
 * @param savedEnd - The last day of the offer as it was saved: it may stay, even when it is over.
 */
export const briefSchema = (savedEnd: string) =>
  z
    .object({
      product_id: z.string().min(1, "briefs.eproduct"),
      price: typedPrice.min(1, "briefs.eprice"),
      original_price: typedPrice,
      goal: z.enum(["", ...GOALS]).pipe(z.enum(GOALS, { error: "briefs.egoal" })),
      buyers: z.string(),
      occasion: z.enum(["", ...OCCASIONS]),
      offer_text: z.string().trim().max(200, "briefs.eofferLong"),
      offer_ends_on: z.string().refine((day) => !day || day === savedEnd || day >= today(), "briefs.eends"),
      language: z.enum(["", ...LANGUAGE_CODES]),
      size: z.enum(["", ...SIZES]),
      notes: z.string().trim().max(500, "briefs.enotes"),
    })
    .refine(isDiscount, { path: ["original_price"], error: "products.epair" })
    .refine((form) => form.goal !== "offer" || form.original_price || form.offer_text, {
      path: ["offer_text"],
      error: "briefs.eoffer",
    })
    .refine((form) => form.buyers !== "festive_shoppers" || form.occasion, {
      path: ["occasion"],
      error: "briefs.eoccasion",
    });

/** What the brief form holds. `buyers` is the name of a group, the id of an own audience, or empty. */
export type BriefFormInput = z.input<ReturnType<typeof briefSchema>>;
/** What a checked brief form holds. */
export type BriefForm = z.output<ReturnType<typeof briefSchema>>;
/** A box of the brief form. */
export type BriefBox = keyof BriefFormInput;

/** The form of a brief, or an empty one; the price comes from its product. */
export const briefForm = (brief: Brief | null, product: Product | null): BriefFormInput => ({
  product_id: String(brief?.product_id ?? product?.id ?? ""),
  price: plainAmount(product?.price),
  original_price: plainAmount(product?.original_price),
  goal: brief?.goal ?? "",
  buyers: String(brief?.segment ?? brief?.audience_id ?? ""),
  occasion: brief?.occasion ?? "",
  offer_text: brief?.offer_text ?? "",
  offer_ends_on: brief?.offer_ends_on ?? "",
  language: brief?.language ?? "",
  size: brief?.size ?? "",
  notes: brief?.notes ?? "",
});

/** What the form sends. A language, a format or buyers that nobody chose are left to the server. */
export function briefBody(form: BriefForm, saved: Brief | null): BriefBody {
  const segment = SEGMENTS.find((one) => one === form.buyers) ?? null;
  return {
    goal: form.goal,
    segment,
    audience_id: segment || !form.buyers ? null : Number(form.buyers),
    occasion: form.occasion || null,
    offer_text: form.offer_text || null,
    notes: form.notes || null,
    // The API refuses a day that is over, so one that did not change is not sent.
    ...(form.offer_ends_on === (saved?.offer_ends_on ?? "") ? {} : { offer_ends_on: form.offer_ends_on || null }),
    ...(form.language ? { language: form.language } : {}),
    ...(form.size ? { size: form.size } : {}),
  };
}

/** Whether the prices in the form are other ones than those of the product. */
export const pricesChanged = (form: Pick<BriefForm, "price" | "original_price">, product: Product): boolean =>
  readPrice(form.price) !== readPrice(product.price ?? "") ||
  readPrice(form.original_price) !== readPrice(product.original_price ?? "");

/** The box of the form that shows a field of the draft: a group and an own audience share one. */
export const boxOf = (field: Schemas["BriefField"]): BriefBox =>
  field === "segment" || field === "audience_id" ? "buyers" : field;

/** The boxes that the draft fills in, with their values. */
export function draftValues(draft: BriefDraft): Partial<BriefFormInput> {
  const all: Partial<BriefFormInput> = {
    product_id: String(draft.product_id ?? ""),
    goal: draft.goal ?? "",
    price: plainAmount(draft.price),
    original_price: plainAmount(draft.original_price),
    offer_text: draft.offer_text ?? "",
    buyers: String(draft.segment ?? draft.audience_id ?? ""),
    occasion: draft.occasion ?? "",
    language: draft.language ?? "",
    size: draft.size ?? "",
  };
  const filled = new Set<string>(draft.inferred_fields.map(boxOf));
  return Object.fromEntries(Object.entries(all).filter(([box]) => filled.has(box)));
}

const age = z.string().refine((typed) => {
  const years = readPrice(typed);
  return years !== null && Number.isInteger(years) && years >= MIN_AGE && years <= MAX_AGE;
}, "audiences.eage");

/** The audience form, with the limits of the API's AudienceCreate. */
export const audienceSchema = z
  .object({
    name: z.string().trim().min(1, "audiences.ename").max(100, "audiences.enameLong"),
    age_min: age,
    age_max: age,
    gender_focus: z.enum(GENDERS),
    location_type: z.enum(["", ...PLACES]),
    language: z.enum(LANGUAGE_CODES),
    reading_level: z.enum(READING_LEVELS),
    spending: z.enum(["", ...SPENDING]),
    interests: z.string().refine((text) => {
      const lines = readLines(text);
      return lines.length <= 10 && lines.every((line) => line.length <= 40);
    }, "audiences.einterests"),
  })
  .refine(
    (form) => {
      const [youngest, oldest] = [readPrice(form.age_min), readPrice(form.age_max)];
      return youngest === null || oldest === null || youngest <= oldest;
    },
    { path: ["age_max"], error: "audiences.eages" },
  );

/** What the audience form holds; the interests have one entry per line. */
export type AudienceForm = z.infer<typeof audienceSchema>;

/** The form of an audience, or one with the usual choices. */
export const audienceForm = (audience: Audience | null): AudienceForm => ({
  name: audience?.name ?? "",
  age_min: String(audience?.age_min ?? 18),
  age_max: String(audience?.age_max ?? 65),
  gender_focus: audience?.gender_focus ?? "any",
  location_type: audience?.location_type ?? "",
  language: audience?.language ?? "bn",
  reading_level: audience?.reading_level ?? "everyday",
  spending: audience?.spending ?? "",
  interests: audience?.interests.join("\n") ?? "",
});

/** What the audience form sends. */
export const audienceBody = (form: AudienceForm): AudienceBody => ({
  ...form,
  age_min: Number(readPrice(form.age_min)),
  age_max: Number(readPrice(form.age_max)),
  location_type: form.location_type || null,
  spending: form.spending || null,
  interests: readLines(form.interests),
});
