import { useTranslation } from "react-i18next";

import { FIELDS } from "../model";
import type { Session } from "../session";
import { wordsBox } from "./controls";

/** Who wrote the words, when it was not the AI alone. */
const OTHER_SOURCES = ["you", "basic", "mixed"];

/** The words of the ad, each with a button that asks the AI for others. */
export function WordsCard({ ed }: { ed: Session }) {
  const { t } = useTranslation();
  const { s } = ed;
  const { design } = s.doc;
  const done = s.phase === "done";
  return (
    <details className="cr-card fold" id="foldText" open>
      <summary>{t("editor.words")}</summary>
      <div id="texts" className="texts">
        {FIELDS.filter((k) => k === "desc" || k in design.pieces).map((k) => {
          const label = t(`editor.word.${k}`);
          const props = {
            id: `f_${k}`,
            "data-testid": `field-${k}`,
            className: "inp",
            disabled: !done,
            placeholder: done ? "" : t("editor.words.later"),
            lang: s.lang,
            style: { fontFamily: s.lang === "bn" ? "'Hind Siliguri'" : "" },
            value: done ? design.words[k] || "" : "",
            ...wordsBox(ed, k),
          };
          return (
            <div key={k}>
              <div className="tx-head">
                <label htmlFor={`f_${k}`}>{label}</label>
                <span data-badge="" className="badge">
                  {t(`editor.badge.${OTHER_SOURCES.includes(s.copySource) ? s.copySource : "ai"}`)}
                </span>{" "}
                <button
                  type="button"
                  className="btn-line"
                  data-regen={k}
                  aria-label={s.regenBusy === k ? undefined : t("editor.rewriteOne", { what: label })}
                  disabled={!done || s.regenBusy === k}
                  onClick={() => void ed.rewrite(k)}
                >
                  {t(s.regenBusy === k ? "editor.rewriting" : "editor.rewrite")}
                </button>
              </div>{" "}
              {k === "desc" ? <textarea rows={3} {...props} /> : <input {...props} />}
            </div>
          );
        })}
      </div>
    </details>
  );
}
