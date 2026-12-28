import { useTranslation } from "react-i18next";

import type { RenderSpec } from "../api";
import { templateOf } from "../model";
import type { Session } from "../session";
import { picker } from "./controls";

/** What lies behind the pieces: a colour, a picture, or one an AI paints. */
export function BackgroundCard({ ed, spec }: { ed: Session; spec: RenderSpec }) {
  const { t } = useTranslation();
  const { s } = ed;
  const { design } = s.doc;
  const template = templateOf(spec, design.template);
  return (
    <details className="cr-card fold" id="secLook">
      <summary>{t("editor.background")}</summary>
      <div className="tp-grid">
        <label className="tp-size">
          <span>{t("editor.background.colour")}</span>{" "}
          <input
            id="bgColor"
            type="color"
            aria-label={t("editor.background.colourAria")}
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
          {t("editor.background.standard")}
        </button>
      </div>
      <p className="sec-t">{t("editor.background.hint")}</p>
      <span className="lbl" id="lBg">
        {t("editor.background.picture")}
      </span>
      <div id="bgs" className="bgs" role="group" aria-labelledby="lBg">
        <button
          type="button"
          className="bg-opt"
          data-b="-1"
          aria-pressed={design.background === null}
          title={t("editor.background.plain")}
          onClick={() => {
            ed.setBackground(null);
          }}
        >
          <span className="bg-sw" style={{ background: template.background }} />
          {t("editor.background.none")}
        </button>
        {spec.backgrounds.map((b, i) => (
          <button
            type="button"
            className="bg-opt"
            data-b={i}
            key={b.key}
            aria-pressed={b.key === design.background}
            title={t(`editor.scene.${b.key}`, b.label)}
            onClick={() => {
              ed.setBackground(b.key);
            }}
          >
            <span className="bg-sw" style={{ background: `url('${b.image_url}') center/cover` }} />
            {t(`editor.scene.${b.key}`, b.label)}
          </button>
        ))}
      </div>
      <div id="aiBg" className="ai-bg" hidden={!s.aiInfo.available || s.phase !== "done"}>
        <span className="lbl" id="lAiBg">
          {t("editor.background.ai")}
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
              {t(`editor.mood.${m.key}`, m.label)}
            </button>
          ))}
        </div>
        <div className="tp-row">
          <button type="button" id="aiBgGo" className="btn sm" disabled={s.aiBusy} onClick={() => void ed.paintAiBg()}>
            {s.aiBusy ? t("editor.background.painting") : t("editor.background.paint")}
          </button>
        </div>
        <p id="aiBgNote" className="sec-t">
          {t("editor.background.aiHint")}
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
        {` ${t("editor.background.panel")} `}
        <small>{t("editor.background.panelWhen")}</small>
      </label>
    </details>
  );
}
