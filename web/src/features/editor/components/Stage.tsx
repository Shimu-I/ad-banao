import { useTranslation } from "react-i18next";

import type { RenderSpec } from "../api";
import { isText } from "../model";
import { canRedo, canUndo, MAX_UNDO } from "../reducer";
import type { Session } from "../session";
import { AdCanvas } from "./AdCanvas";
import { MissingLettersNotice } from "./MissingLettersNotice";

/** The ad itself with its colours, sizes, undo, saving state, Approve and Download. */
export function Stage({ ed, spec }: { ed: Session; spec: RenderSpec }) {
  const { t: text } = useTranslation();
  const { s } = ed;
  const { design } = s.doc;
  const a = ed.approval();
  return (
    <section className="cr-stage" aria-labelledby="hCanvas">
      <h2 id="hCanvas" className="sr-only">
        {text("editor.stage")}
      </h2>
      <div className="cr-card cr-canvas-card">
        <div className="cr-bar">
          <div
            id="tpls"
            className="tpls"
            role="group"
            hidden={design.look !== undefined}
            aria-label={text("editor.colours")}
          >
            {(design.look ? [] : spec.templates).map((t, i) => (
              <button
                type="button"
                key={t.key}
                data-t={i}
                data-testid={`template-${String(i)}`}
                aria-pressed={t.key === design.template}
                aria-label={text("editor.coloursOne", { name: text(`editor.template.${t.key}`, t.label) })}
                title={text(`editor.template.${t.key}`, t.label)}
                style={{ background: t.background }}
                onClick={() => {
                  ed.dispatch({ type: "template", template: t.key });
                }}
              >
                <b style={{ background: t.accent }} />
              </button>
            ))}
          </div>
          <div id="sizes" className="sizes" role="group" aria-label={text("editor.size")}>
            {spec.sizes.map(({ key: k, width, height }) => (
              <button
                type="button"
                className="chip-btn"
                key={k}
                data-s={k}
                aria-pressed={k === design.size}
                title={`${String(width)}×${String(height)}`}
                onClick={() => {
                  ed.dispatch({ type: "size", size: k });
                }}
              >
                {text(`editor.format.${k}`)}
              </button>
            ))}
          </div>
          <div className="undo">
            <button
              type="button"
              className="tb"
              id="undo"
              data-testid="undo"
              aria-label={text("editor.undo", { n: MAX_UNDO })}
              aria-keyshortcuts="Control+Z Meta+Z"
              disabled={!canUndo(s.doc)}
              onClick={ed.undo}
            >
              ↶
            </button>
            <button
              type="button"
              className="tb"
              id="redo"
              data-testid="redo"
              aria-label={text("editor.redo", { n: MAX_UNDO })}
              aria-keyshortcuts="Control+Y Meta+Y"
              disabled={!canRedo(s.doc)}
              onClick={ed.redo}
            >
              ↷
            </button>
          </div>
        </div>
        <div className="cv-wrap">
          <AdCanvas ed={ed} spec={spec} frozen={s.typingIn} />
        </div>
        <MissingLettersNotice
          spec={spec}
          language={s.lang}
          words={Object.keys(design.words)
            .filter(isText)
            .map((k) => design.words[k])}
        />
        <p id="progress" className="progress" hidden={s.progress == null} aria-live="polite">
          {s.progress}
        </p>
        <div className="save-row">
          <p
            id="saveState"
            data-testid="save-state"
            className="sec-t"
            aria-live="polite"
            style={s.saveBad ? { color: "#b3261e" } : undefined}
          >
            {s.saveMsg}
          </p>
          <a
            id="savedPic"
            data-testid="saved-picture"
            className="btn-line sm"
            href={s.savedPic ?? "#"}
            target="_blank"
            rel="noopener"
            hidden={!s.savedPic}
          >
            {text("editor.savedPicture")}
          </a>
        </div>
        <div className="st-actions">
          <button
            id="approve"
            data-testid="approve"
            type="button"
            className="btn"
            disabled={!a.canApprove}
            onClick={() => void ed.approve()}
          >
            {text(s.approved ? "editor.approved" : s.approving ? "editor.approving" : "editor.approve")}
          </button>
          <button
            id="export"
            data-testid="download"
            type="button"
            className="btn-line"
            disabled={!a.canDownload}
            onClick={() => void ed.download()}
          >
            {text(s.exporting ? "editor.downloading" : "editor.download")}
          </button>
        </div>
        <p id="appHint" data-testid="approval-hint" className="sec-t">
          {a.hint}
        </p>
        <p className="hint">{text("editor.stage.hint")}</p>
      </div>
    </section>
  );
}
