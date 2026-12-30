import { z } from "zod";

const MAX_PRICE = 9_999_999_999.99;
// The numbers the API reads (backend/app/domain/normalize.py): commas only where thousands or lakhs are split.
const NUMBER = /^(?:(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d{1,2})?|\.\d{1,2})$/;
const BANGLA_ZERO = 0x09e6;

/**
 * The amount somebody typed, in either kind of digits; null when it is not clearly one.
 * It only checks the form: the API gets the price as it was typed.
 */
export function readPrice(typed: string): number | null {
  const plain = typed.trim().replace(/[০-৯]/g, (digit) => String((digit.codePointAt(0) ?? 0) - BANGLA_ZERO));
  return NUMBER.test(plain) ? Number(plain.replaceAll(",", "")) : null;
}

/** A box for a price; it may stay empty. The message is a locale key. */
export const typedPrice = z
  .string()
  .trim()
  .refine((typed) => {
    const amount = readPrice(typed);
    return typed === "" || (amount !== null && amount > 0 && amount <= MAX_PRICE);
  }, "products.eprice");

/** Whether the old price is above the price, or one of them is missing or unreadable. */
export function isDiscount(form: { price: string; original_price: string }): boolean {
  const [now, before] = [readPrice(form.price), readPrice(form.original_price)];
  return now === null || before === null || before > now;
}

/** A saved price for a box: "285.00" is shown as "285", and none as an empty box. */
export const plainAmount = (saved: string | null | undefined): string => saved?.replace(/\.00$/, "") ?? "";
