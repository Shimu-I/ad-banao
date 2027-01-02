/** The currencies the API knows; the first is the usual one. */
export const CURRENCIES = ["BDT", "USD", "EUR", "GBP", "INR"] as const;

const MARKS: Partial<Record<string, string>> = { BDT: "৳", USD: "$", EUR: "€", GBP: "£", INR: "₹" };
const GROUPED = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** What stands before an amount: the sign of the currency, or its code when it has none here. */
export const currencyMark = (currency: string): string => MARKS[currency] ?? `${currency} `;

/** A text with Bangla digits when the language is Bangla. */
export const digitsOf = (text: string, lang: string): string =>
  lang === "bn" ? text.replace(/\d/g, (digit) => "০১২৩৪৫৬৭৮৯".charAt(Number(digit))) : text;

/**
 * A price for reading, such as "৳1,285", or "৳১,২৮৫" in Bangla. The server writes the price on the picture of an ad
 * with the same rules (`format_price` in backend/app/domain/money.py).
 *
 * @param amount - The API's decimal text, such as "1285.00".
 */
export const formatPrice = (amount: string, currency: string, lang: string): string =>
  currencyMark(currency) + digitsOf(GROUPED.format(Number(amount)).replace(/\.00$/, ""), lang);
