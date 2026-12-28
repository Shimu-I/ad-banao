import { z } from "zod";

import type { Brand, BrandBody } from "./api";

/** The most colours one list holds. */
export const MAX_COLORS = 12;

const colors = z.array(z.string().regex(/^#[0-9A-F]{6}$/)).max(MAX_COLORS);

/**
 * The brand form, with the limits of the API's BrandCreate. The messages are locale keys: the form translates them, so
 * they follow the language switch.
 */
export const brandSchema = z.object({
  name: z.string().trim().min(1, "brands.ename").max(200, "brands.enameLong"),
  primary_colors: colors,
  secondary_colors: colors,
  tone_notes: z.string().trim().max(2000, "brands.etone"),
});

/** What the brand form holds. */
export type BrandForm = z.infer<typeof brandSchema>;

/** The form of a brand, or an empty one. */
export const brandForm = (brand: Brand | null): BrandForm => ({
  name: brand?.name ?? "",
  primary_colors: brand?.primary_colors ?? [],
  secondary_colors: brand?.secondary_colors ?? [],
  tone_notes: brand?.tone_notes ?? "",
});

/** What the form sends; an empty box clears the old value. */
export const brandBody = (form: BrandForm): BrandBody => ({ ...form, tone_notes: form.tone_notes || null });
