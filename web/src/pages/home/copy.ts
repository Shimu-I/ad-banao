/* The words of the home page and of its sign-in screen, in English and Bangla (the words themselves are in src/locales). */

import { bn } from "@/shared/i18n/locales/bn";
import { en } from "@/shared/i18n/locales/en";

export type Lang = "en" | "bn";

/** The home page's words. They live in the shared locale files with the other pages' words. */
export const I18N: Record<Lang, Record<string, string>> = { en, bn };

/** The sign-in and sign-up screen's words: the locale keys that start with "auth.", without that start. */
const authWords = (all: Record<string, string>) =>
  Object.fromEntries(
    Object.entries(all)
      .filter(([k]) => k.startsWith("auth."))
      .map(([k, v]) => [k.slice(5), v]),
  );
export const AUTH: Record<Lang, Record<string, string>> = { en: authWords(en), bn: authWords(bn) };

export function translate(lang: Lang, k: string, v?: Record<string, string | number>): string {
  let s = I18N[lang]?.[k] ?? I18N.en[k] ?? k;
  if (v) for (const [a, b] of Object.entries(v)) s = s.split("{" + a + "}").join(String(b));
  return s;
}
