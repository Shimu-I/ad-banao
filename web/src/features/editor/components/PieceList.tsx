import { useTranslation } from "react-i18next";

import { isExtra, PIECES } from "../model";
import type { Session } from "../session";

function LayerList({ ed }: { ed: Session }) {
  const { t } = useTranslation();
  const { s } = ed;
  const { pieces, words } = s.doc.design;
  const keys = [
    ...PIECES.filter((k) => k in pieces && (k !== "logo" || s.logoUrl)),
    ...Object.keys(pieces).filter(isExtra),
  ];
  return (
    <>
      {keys.map((k) => {
        const e = pieces[k],
          label = isExtra(k)
            ? t("editor.piece.extra", { text: (words[k] || "").slice(0, 22) })
            : t(`editor.piece.${k}`),
          act = e.hidden ? "show" : "hide";
        return (
          <li key={k} className={`${s.doc.selected === k ? "on" : ""}${e.hidden ? " off" : ""}`}>
            <button
              type="button"
              className="ly-name"
              data-pick={k}
              onClick={() => {
                ed.select(k);
              }}
            >
              {label}
            </button>
            <button
              type="button"
              className="ly-btn"
              data-vis={k}
              aria-label={t(`editor.${act}One`, { what: label })}
              title={t(`editor.${act}`)}
              onClick={() => {
                ed.dispatch({ type: act, piece: k });
              }}
            >
              {t(`editor.${act}`)}
            </button>
            {isExtra(k) && (
              <button
                type="button"
                className="ly-btn"
                data-del={k}
                aria-label={t("editor.deleteOne", { what: label })}
                title={t("editor.delete")}
                onClick={() => {
                  ed.dispatch({ type: "remove", piece: k });
                }}
              >
                ✕
              </button>
            )}
          </li>
        );
      })}
    </>
  );
}

/** The pieces on the ad: pick, hide, show or remove one, or add a text. */
export function PieceList({ ed }: { ed: Session }) {
  const { t } = useTranslation();
  return (
    <details className="cr-card fold" id="secPieces" open>
      <summary>{t("editor.pieces")}</summary>
      <p className="sec-t pc-hint">{t("editor.pieces.hint")}</p>
      <ul id="layers" className="layers">
        {ed.s.adId !== null && <LayerList ed={ed} />}
      </ul>
      <button type="button" id="addText" className="btn-line sm" onClick={ed.addText}>
        {t("editor.addText")}
      </button>
    </details>
  );
}
