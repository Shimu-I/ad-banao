import { z } from "zod";

import { readLines } from "@/shared/lib/lines";
import { CURRENCIES } from "@/shared/lib/money";
import { isDiscount, plainAmount, readPrice, typedPrice } from "@/shared/lib/price";

import type { Product, ProductBody } from "./api";

export { readPrice };

const list = (entries: number, length: number, message: string) =>
  z.string().refine((text) => {
    const lines = readLines(text);
    return lines.length <= entries && lines.every((line) => line.length <= length);
  }, message);

/**
 * The product form, with the limits of the API's ProductCreate. The messages are locale keys: the form translates them,
 * so they follow the language switch.
 */
export const productSchema = z
  .object({
    brand_id: z.string().min(1, "products.ebrand"),
    name: z.string().trim().min(1, "products.ename").max(300, "products.enameLong"),
    price: typedPrice,
    original_price: typedPrice,
    currency: z.enum(CURRENCIES),
    unit: z.string().trim(),
    description: z.string().trim().max(5000, "products.edescription"),
    key_features: list(20, 200, "products.efeatures"),
    allowed_claims: list(50, 300, "products.eclaims"),
  })
  .refine(isDiscount, { path: ["original_price"], error: "products.epair" });

/** What the product form holds; the lists have one entry per line. */
export type ProductForm = z.infer<typeof productSchema>;

/**
 * The form of a product, or an empty one.
 *
 * @param brandId - The brand already chosen for a new product, when there is only one.
 */
export const productForm = (product: Product | null, brandId?: number): ProductForm => ({
  brand_id: String(product?.brand_id ?? brandId ?? ""),
  name: product?.name ?? "",
  price: plainAmount(product?.price),
  original_price: plainAmount(product?.original_price),
  currency: CURRENCIES.find((code) => code === product?.currency) ?? "BDT",
  unit: product?.unit ?? "",
  description: product?.description ?? "",
  key_features: product?.key_features.join("\n") ?? "",
  allowed_claims: product?.allowed_claims.join("\n") ?? "",
});

/** What the form sends; an empty box clears the old value. */
export const productBody = (form: ProductForm): ProductBody => ({
  name: form.name,
  price: form.price || null,
  original_price: form.original_price || null,
  currency: form.currency,
  unit: form.unit || null,
  description: form.description || null,
  key_features: readLines(form.key_features),
  allowed_claims: readLines(form.allowed_claims),
});
