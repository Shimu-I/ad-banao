import { FIELDS } from "../model";
import type { Session } from "../session";
import { wordsBox } from "./controls";

const BADGES: Partial<Record<string, string>> = {
  you: "Edited by you",
  basic: "Basic text",
  mixed: "Partly AI, partly you",
};

/** The words of the ad, each with a button that asks the AI for others. */
export function WordsCard({ ed }: { ed: Session }) {
  const { s } = ed;
  const { design } = s.doc;
  const done = s.phase === "done";
  return (
    <details className="cr-card fold" id="foldText" open>
      <summary>Edit the words</summary>
      <div id="texts" className="texts">
        {FIELDS.map(([k, l, area]) => {
          const props = {
            id: `f_${k}`,
            "data-testid": `field-${k}`,
            className: "inp",
            disabled: !done,
            placeholder: done ? "" : "Appears after you create your ad",
            style: { fontFamily: s.lang === "bn" ? "'Hind Siliguri'" : "" },
            value: done ? design.words[k] || "" : "",
            ...wordsBox(ed, k),
          };
          return (
            <div key={k}>
              <div className="tx-head">
                <label htmlFor={`f_${k}`}>{l}</label>
                <span data-badge="" className="badge">
                  {BADGES[s.copySource] ?? "Written by AI"}
                </span>{" "}
                <button
                  type="button"
                  className="btn-line"
                  data-regen={k}
                  aria-label={`Regenerate ${l}`}
                  disabled={!done || s.regenBusy === k}
                  onClick={() => void ed.rewrite(k)}
                >
                  {s.regenBusy === k ? "Writing…" : "Rewrite"}
                </button>
              </div>{" "}
              {area ? <textarea rows={3} {...props} /> : <input {...props} />}
            </div>
          );
        })}
      </div>
    </details>
  );
}
