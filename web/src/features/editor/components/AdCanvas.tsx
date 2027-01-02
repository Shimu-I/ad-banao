import { memo, useEffect, useRef, type CSSProperties, type ReactNode } from "react";
import { useTranslation } from "react-i18next";

import type { RenderSpec } from "../api";
import { coloursOf, inkOf, isCentred, isExtra, isFixed, isText, percent, showPrice } from "../model";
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
    t = coloursOf(spec, design),
    centred = isCentred(spec, design.look),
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
      oldPrice = orig && showPrice(orig, s.form.cur, s.lang);
    /** What a screen reader says for a piece: its kind, the words on it, and the keys. */
    const named = (k: string) => {
      const kind = text(`editor.piece.${isExtra(k) ? "text" : k}`);
      const words =
        k === "price" ? [oldPrice, ed.priceStr(), s.form.unit] : isText(k) || isFixed(k) ? [design.words[k]] : [];
      return text("editor.piece.keys", { what: [kind, words.filter(Boolean).join(" ")].filter(Boolean).join(", ") });
    };
    /** The colours of the words while someone types over the picture. */
    const typing = (k: string) =>
      ({
        "--ink": els[k].color ?? inkOf(k, t, design.look),
        "--ground": els[k].fill ?? (k === "button" || (k === "price" && !design.look) ? t.accent : paper),
      }) as CSSProperties;
    const ed_ = (k: string, words: ReactNode) => (
      <span className="ed" data-ed={k} key={`${k}-${String(s.editGen)}`}>
        {words}
      </span>
    );
    const box = (k: string, children: ReactNode, st: () => CSSProperties = () => ({})) => {
      if (!(k in els) || els[k].hidden) return null;
      const e = els[k],
        on = selected === k,
        // A designed piece fills its place, whatever the length of its words.
        place: CSSProperties = e.h ? { height: percent(e.h), padding: 0, textAlign: centred ? "center" : "left" } : {};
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
            fontSize: e.fs ? `${String(e.fs)}cqw` : undefined,
            ...st(),
            ...place,
            ...(on ? { outline: `2px dashed ${t.accent}`, outlineOffset: "5px" } : {}),
          }}
        >
          {children}
          {on &&
            e.fs &&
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
          "logo" in els &&
          box(
            "logo",
            <img
              src={s.logoUrl}
              alt={text("editor.piece.logo")}
              style={
                els.logo.h
                  ? { opacity: 0, width: "100%", height: "100%" }
                  : { opacity: 0, display: "block", height: "2.6em", maxWidth: "30cqw", objectFit: "contain" }
              }
            />,
          )}
        {box("headline", ed_("headline", design.words.headline), () => ({
          ...typing("headline"),
          fontWeight: 700,
          lineHeight: 1.15,
        }))}
        {box("tagline", ed_("tagline", design.words.tagline), () => ({ ...typing("tagline"), lineHeight: 1.3 }))}
        {box("badge", null)}
        {box("contact", null)}
        {box(
          "price",
          <>
            {orig && <s style={{ fontSize: ".6em", marginRight: ".4em" }}>{oldPrice}</s>}
            {ed_("price", ed.priceStr())}
            <small style={{ fontSize: ".5em", marginLeft: ".4em", fontWeight: 500 }}>{s.form.unit}</small>
          </>,
          () => ({ ...typing("price"), padding: ".3em .7em", fontWeight: 700 }),
        )}
        {box("button", ed_("button", design.words.button), () => ({
          ...typing("button"),
          padding: ".5em 1.1em",
          fontWeight: 700,
        }))}
        {Object.keys(els)
          .filter(isExtra)
          .map((k) => box(k, ed_(k, design.words[k]), () => ({ ...typing(k), fontWeight: 500, lineHeight: 1.3 })))}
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
