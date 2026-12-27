import type { RenderSpec } from "../api";
import { templateOf } from "../model";
import type { Session } from "../session";
import { picker } from "./controls";

/** What lies behind the pieces: a colour, a picture, or one an AI paints. */
export function BackgroundCard({ ed, spec }: { ed: Session; spec: RenderSpec }) {
  const { s } = ed;
  const { design } = s.doc;
  const template = templateOf(spec, design.template);
  return (
    <details className="cr-card fold" id="secLook">
      <summary>Background</summary>
      <div className="tp-grid">
        <label className="tp-size">
          <span>Ad colour</span>{" "}
          <input
            id="bgColor"
            type="color"
            aria-label="Colour of the ad"
            className="tp-color"
            value={design.adColour ?? template.background}
            {...picker(ed, (value) => ({ type: "adColour", value, live: true }))}
          />
        </label>
        <button
          type="button"
          id="bgColorClear"
          className="btn-line sm"
          hidden={design.adColour === null}
          onClick={() => {
            ed.dispatch({ type: "adColour", value: null });
          }}
        >
          Use the standard colour
        </button>
      </div>
      <p className="sec-t">This is the colour of the ad itself, including the solid side panel.</p>
      <span className="lbl" id="lBg">
        Background picture
      </span>
      <div id="bgs" className="bgs" role="group" aria-labelledby="lBg">
        <button
          type="button"
          className="bg-opt"
          data-b="-1"
          aria-pressed={design.background === null}
          title="Plain colour"
          onClick={() => {
            ed.setBackground(null);
          }}
        >
          <span className="bg-sw" style={{ background: template.background }} />
          Colour
        </button>
        {spec.backgrounds.map((b, i) => (
          <button
            type="button"
            className="bg-opt"
            data-b={i}
            key={b.key}
            aria-pressed={b.key === design.background}
            title={b.label}
            onClick={() => {
              ed.setBackground(b.key);
            }}
          >
            <span className="bg-sw" style={{ background: `url('${b.image_url}') center/cover` }} />
            {b.label}
          </button>
        ))}
      </div>
      <div id="aiBg" className="ai-bg" hidden={!s.aiInfo.available || s.phase !== "done"}>
        <span className="lbl" id="lAiBg">
          Creative background made by AI
        </span>
        <div id="aiMoods" className="post-plats" role="group" aria-labelledby="lAiBg">
          {s.aiInfo.moods.map((m) => (
            <button
              type="button"
              className="chip-btn"
              data-mood={m.key}
              key={m.key}
              aria-pressed={m.key === s.aiMood}
              onClick={() => {
                ed.chooseMood(m.key);
              }}
            >
              {m.label}
            </button>
          ))}
        </div>
        <div className="tp-row">
          <button type="button" id="aiBgGo" className="btn sm" disabled={s.aiBusy} onClick={() => void ed.paintAiBg()}>
            {s.aiBusy ? "Painting… this can take a few seconds" : "Paint a background"}
          </button>
        </div>
        <p id="aiBgNote" className="sec-t">
          The AI paints only the scene behind your ad. Your photo, words and price are never changed or written by the
          AI.
        </p>
      </div>
      <label className="chk-row">
        <input
          type="checkbox"
          id="panelTog"
          checked={design.panel}
          onChange={(e) => {
            ed.dispatch({ type: "panel", on: e.target.checked });
          }}
        />
        {" Solid colour panel behind the words "}
        <small>(when a background picture is used)</small>
      </label>
    </details>
  );
}
