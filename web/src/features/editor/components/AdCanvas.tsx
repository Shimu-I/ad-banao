import { memo, useEffect, useRef, type CSSProperties, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { RenderSpec } from "../api";
import { digits, isExtra, isText, SYM, percent, templateOf } from "../model";
import type { Session } from "../session";

const CORNERS = ["tl", "tr", "bl", "br"] as const;
const cornerCursor = (c: string) => (c === "tl" || c === "br" ? "nwse-resize" : "nesw-resize");

interface CanvasProps {
  ed: Session;
  spec: RenderSpec;
}

/** The server's picture of the ad, with a see-through handle over each piece to select, move, resize and type in it. */
function Canvas({ ed, spec }: CanvasProps) {
  const canvas = useRef<HTMLDivElement>(null);
  useEffect(() => ed.listen(canvas.current), [ed]);
  const { t: text } = useTranslation();
  const { s } = ed;
  const { design, selected } = s.doc;
  const z = spec.sizes.find((size) => size.key === design.size) ?? spec.sizes[0],
    t = templateOf(spec, design.template),
    r = z.width / z.height;
  const style = {
    "--ar": `${String(z.width)} / ${String(z.height)}`,
    "--rr": r,
    "--cw": `max(16rem, calc((100svh / var(--z, 1) - 24rem) * ${String(r)}))`,
    fontFamily: "var(--font-sans)", // the renderer's fonts, so that a handle is as wide as its words
  } as CSSProperties;

  let inner: ReactNode;
  if (s.phase === "empty") {
    inner = (
      <div className="cv-empty">
        <div>
          <b>{text("editor.stage.empty")}</b>
          <span>{text("editor.stage.emptyText")}</span>
        </div>
      </div>
    );
  } else if (s.phase === "generating") {
    inner = (
      <div className="cv-gen">
        <span>{text("editor.status.making")}</span>
      </div>
    );
  } else {
    const els = design.pieces,
      p = els.photo,
      showPhoto = !p.hidden,
      paper = design.adColour || t.background,
      picture = ed.picture(),
      selPhoto = selected === "photo",
      orig = s.form.orig.trim(),
      oldPrice = orig && SYM[s.form.cur] + digits(orig, s.lang);
    /** What a screen reader says for a piece: its kind, the words on it, and the keys. */
    const named = (k: string) => {
      const kind = text(`editor.piece.${isExtra(k) ? "text" : k}`);
      const words = k === "price" ? [oldPrice, ed.priceStr(), s.form.unit] : isText(k) ? [design.words[k]] : [];
      return text("editor.piece.keys", { what: [kind, words.filter(Boolean).join(" ")].filter(Boolean).join(", ") });
    };
    /** The colours of the words while someone types over the picture. */
    const typing = (k: string, ink: string, ground: string) =>
      ({ "--ink": els[k].color || ink, "--ground": els[k].fill || ground }) as CSSProperties;
    const ed_ = (k: string, words: ReactNode) => (
      <span className="ed" data-ed={k} key={`${k}-${String(s.editGen)}`}>
        {words}
      </span>
    );
    const box = (k: string, children: ReactNode, st: CSSProperties = {}) => {
      const e = els[k],
        on = selected === k;
      if (e.hidden) return null;
      return (
        <div
          key={k}
          data-el={k}
          data-testid={`piece-${k}`}
          tabIndex={0}
          role="button"
          aria-label={named(k)}
          style={{
            left: percent(e.x),
            top: percent(e.y),
            width: e.w ? percent(e.w) : "max-content",
            fontSize: `${String(e.fs)}cqw`,
            ...st,
            ...(on ? { outline: `2px dashed ${t.accent}`, outlineOffset: "5px" } : {}),
          }}
        >
          {children}
          {on &&
            CORNERS.map((c) => (
              <i
                key={c}
                className="hd"
                data-c={c}
                style={{
                  [c[1] === "l" ? "left" : "right"]: "-7px",
                  [c[0] === "t" ? "top" : "bottom"]: "-7px",
                  cursor: cornerCursor(c),
                }}
              />
            ))}
        </div>
      );
    };
    inner = (
      <>
        {picture ? (
          <img className="cv-pic" data-testid="ad-picture" src={picture} alt={text("editor.stage")} draggable={false} />
        ) : (
          <div className="cv-gen" />
        )}
        {showPhoto && (
          <div
            data-photo="1"
            data-testid="piece-photo"
            tabIndex={0}
            role="button"
            aria-label={named("photo")}
            style={{
              position: "absolute",
              left: percent(p.x),
              top: percent(p.y),
              width: percent(p.w ?? 100),
              height: percent(p.h ?? 100),
              overflow: "hidden",
              ...(selPhoto
                ? { outline: `3px dashed ${t.accent}`, outlineOffset: "-3px", cursor: "move", touchAction: "none" }
                : {}),
            }}
          >
            {selPhoto &&
              CORNERS.map((c) => (
                <i
                  key={c}
                  className="hd"
                  data-c={c}
                  style={{
                    [c[1] === "l" ? "left" : "right"]: "6px",
                    [c[0] === "t" ? "top" : "bottom"]: "6px",
                    pointerEvents: "auto",
                    cursor: cornerCursor(c),
                    width: "14px",
                    height: "14px",
                  }}
                />
              ))}
          </div>
        )}
        {s.logoUrl &&
          box(
            "logo",
            <img
              src={s.logoUrl}
              alt={text("editor.piece.logo")}
              style={{ opacity: 0, display: "block", height: "2.6em", maxWidth: "30cqw", objectFit: "contain" }}
            />,
          )}
        {box("headline", ed_("headline", design.words.headline), {
          ...typing("headline", t.text, paper),
          fontWeight: 700,
          lineHeight: 1.15,
        })}
        {box("tagline", ed_("tagline", design.words.tagline), { ...typing("tagline", t.text, paper), lineHeight: 1.3 })}
        {box(
          "price",
          <>
            {orig && <s style={{ fontSize: ".6em", marginRight: ".4em" }}>{oldPrice}</s>}
            {ed_("price", ed.priceStr())}
            <small style={{ fontSize: ".5em", marginLeft: ".4em", fontWeight: 500 }}>{s.form.unit}</small>
          </>,
          { ...typing("price", t.background, t.accent), padding: ".3em .7em", fontWeight: 700 },
        )}
        {box("button", ed_("button", design.words.button), {
          ...typing("button", t.background, t.accent),
          padding: ".5em 1.1em",
          fontWeight: 700,
        })}
        {Object.keys(els)
          .filter(isExtra)
          .map((k) =>
            box(k, ed_(k, design.words[k]), { ...typing(k, t.text, paper), fontWeight: 500, lineHeight: 1.3 }),
          )}
      </>
    );
  }

  return (
    <div id="canvas" lang={s.lang} ref={canvas} data-testid="ad-canvas" className="cv" style={style}>
      {inner}
    </div>
  );
}

/** {@link Canvas}, left alone while someone types straight into a piece: redrawing it would throw the cursor away. */
export const AdCanvas = memo(
  ({ ed, spec }: CanvasProps & { frozen: boolean }) => <Canvas ed={ed} spec={spec} />,
  (_before, { frozen }) => frozen,
);
