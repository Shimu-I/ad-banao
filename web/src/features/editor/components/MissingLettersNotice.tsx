import { useTranslation } from "react-i18next";

import type { RenderSpec } from "../api";

/** Bangla letters and digits. The taka sign (U+09F3) is left out: it says nothing about the language. */
const BANGLA = /[\u0980-\u09F2\u09F4-\u09FF]/;

/** Props of {@link MissingLettersNotice}. */
export interface MissingLettersNoticeProps {
  spec: RenderSpec;
  /** The language the ad is written in. */
  language: string;
  /** The words on the ad. */
  words: string[];
}

/** Says that Bangla words come out as empty boxes, as long as the renderer has no font with these letters. */
export function MissingLettersNotice({ spec, language, words }: MissingLettersNoticeProps) {
  const { t } = useTranslation();
  const canDraw = spec.fonts.some((font) => font.languages.includes("bn"));
  if (canDraw || (language !== "bn" && !words.some((text) => BANGLA.test(text)))) return null;
  return (
    <p role="status" className="mt-2 rounded-control bg-warning-bg p-3 text-body text-warning-fg">
      {t("editor.missingLetters")}
    </p>
  );
}
