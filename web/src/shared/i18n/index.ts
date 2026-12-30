import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import { bn } from "./locales/bn";
import { en } from "./locales/en";

export type Lang = "en" | "bn";
const STORAGE_KEY = "adbanao-lang";

/** The language chosen on this device; another tab may have changed it since this page opened. */
export function readStoredLang(): Lang {
  try {
    return localStorage.getItem(STORAGE_KEY) === "bn" ? "bn" : "en";
  } catch {
    return "en";
  }
}

export function setLang(lang: Lang): void {
  try {
    localStorage.setItem(STORAGE_KEY, lang);
  } catch {
    // storage can be blocked (private windows); the choice then lasts until the page closes
  }
  document.documentElement.lang = lang;
  void i18n.changeLanguage(lang);
}

const initial = readStoredLang();
void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, bn: { translation: bn } },
  lng: initial,
  fallbackLng: "en",
  keySeparator: false, // keys such as "nav.how" are flat names, not nested objects
  nsSeparator: false,
  interpolation: { escapeValue: false },
});
document.documentElement.lang = initial;

export default i18n;
