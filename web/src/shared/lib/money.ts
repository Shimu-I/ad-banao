/** The currencies the API knows; the first is the usual one. */
export const CURRENCIES = ["BDT", "USD", "EUR", "GBP", "INR"] as const;

/**
 * A saved amount for reading, such as "৳1,285" or, on the Bangla pages, with Bangla digits.
 *
 * @param amount - The API's decimal text, such as "1285.00".
 */
export const formatPrice = (amount: string, currency: string, lang: string): string =>
  new Intl.NumberFormat(lang === "bn" ? "bn-BD" : "en-US", {
    style: "currency",
    currency,
    currencyDisplay: "narrowSymbol",
    trailingZeroDisplay: "stripIfInteger",
  }).format(Number(amount));
