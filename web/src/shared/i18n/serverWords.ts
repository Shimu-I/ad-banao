import { formatDate } from "@/shared/lib/dates";
import { digitsOf } from "@/shared/lib/money";

import i18n from ".";

/** The code and values that the API sends next to a sentence (ADR 0063). */
export type MessageWords = { code: string; values: Record<string, unknown> };

/** One result of a check, as the API describes it. */
export type FindingWords = {
  code?: string | null;
  values?: Record<string, unknown> | null;
  message: string;
  suggestion: string | null;
};

const { t } = i18n;
const PART_NAMES = new Set(["field", "where", "label", "pieces"]);
const isDate = (text: string) => /^\d{4}-\d\d-\d\d$/.test(text);
const isNumber = (text: string) => /^\d+(\.\d+)?$/.test(text);
const isObject = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null;

/** Whether a value of an answer is the words of a sentence. */
const isWords = (value: unknown): value is MessageWords =>
  isObject(value) && typeof value.code === "string" && isObject(value.values);

/** The name of a part of the ad or a form, such as "headline" or "extra text 2". */
function partName(name: string): string {
  const [, known = name, number] = /^(.*?)(?: (\d+))?$/.exec(name) ?? [];
  const text = t(`server.part.${known}`, { defaultValue: known });
  return number ? `${text} ${digitsOf(number, i18n.language)}` : text;
}

function valueText(name: string, value: unknown): string {
  if (Array.isArray(value)) return value.map((one) => valueText(name, one)).join(value.some(isWords) ? " " : ", ");
  if (isWords(value)) return said(value) ?? "";
  if (typeof value === "number") return digitsOf(String(value), i18n.language);
  if (typeof value !== "string") return "";
  if (PART_NAMES.has(name)) return partName(value);
  if (isDate(value)) return formatDate(value, i18n.language);
  return isNumber(value) ? digitsOf(value, i18n.language) : value;
}

/** The sentence in the page's language; null when this page does not know its code. */
function said({ code, values }: MessageWords): string | null {
  const key = `server.${code}`;
  if (!i18n.exists(key)) return null;
  const shown = Object.entries(values).map(([name, value]) => [name, valueText(name, value)] as const);
  return t(key, Object.fromEntries(shown));
}

/**
 * A sentence of the server in the page's language.
 *
 * @param sentence - What the server wrote, in English; shown when the words are missing or not known here.
 * @param words - The `words` of the same answer.
 */
export const serverText = (sentence: string, words: unknown): string =>
  (isWords(words) ? said(words) : null) ?? sentence;

/** What is different on the ad: "price: the ad shows ৳450, the product has ৳500". */
function differences(values: Record<string, unknown>): string {
  const nothing = t("server.nothing");
  const found = Object.entries(values).flatMap(([field, one]) => {
    if (!isObject(one)) return [];
    const [on_ad, product] = [one.on_ad, one.product].map((value) =>
      typeof value === "string" && value ? value : nothing,
    );
    return [t("server.difference", { field: partName(field), on_ad, product })];
  });
  return found.join("; ");
}

/**
 * What a check found and what to do about it, in the page's language.
 *
 * @returns `ours` is false when the texts are the server's English ones: for a check from an older version, or a code
 * that this page does not know.
 */
export function findingText({ code, values, message, suggestion }: FindingWords): {
  message: string;
  suggestion: string | null;
  ours: boolean;
} {
  const given = values ?? {};
  const mine = code === "price_differs" ? { differences: differences(given) } : given;
  const text = code ? said({ code: `finding.${code}`, values: mine }) : null;
  if (!code || text === null) return { message, suggestion, ours: false };
  const advice = said({ code: `finding.${code}.advice`, values: mine });
  return { message: text, suggestion: suggestion && (advice ?? suggestion), ours: true };
}
