import { isExtra, PIECES } from "../model";
import type { Session } from "../session";

function LayerList({ ed }: { ed: Session }) {
  const { s } = ed;
  const { pieces, words } = s.doc.design;
  const keys = [
    ...Object.keys(PIECES).filter((k) => k !== "logo" || s.logoUrl),
    ...Object.keys(pieces).filter(isExtra),
  ];
  return (
    <>
      {keys.map((k) => {
        const e = pieces[k],
          label = PIECES[k] || "Text: " + (words[k] || "").slice(0, 22),
          act = e.hidden ? "Show" : "Hide";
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
              aria-label={`${act} ${label}`}
              title={act}
              onClick={() => {
                ed.dispatch({ type: e.hidden ? "show" : "hide", piece: k });
              }}
            >
              {act}
            </button>
            {isExtra(k) && (
              <button
                type="button"
                className="ly-btn"
                data-del={k}
                aria-label={`Delete ${label}`}
                title="Delete"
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
  return (
    <details className="cr-card fold" id="secPieces" open>
      <summary>Pieces on the ad</summary>
      <p className="sec-t pc-hint">Click a piece to edit it. Hide or delete any piece. Add your own text.</p>
      <ul id="layers" className="layers">
        {ed.s.adId !== null && <LayerList ed={ed} />}
      </ul>
      <button type="button" id="addText" className="btn-line sm" onClick={ed.addText}>
        + Add text
      </button>
    </details>
  );
}
