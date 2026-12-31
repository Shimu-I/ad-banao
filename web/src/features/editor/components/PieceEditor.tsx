import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";

import type { RenderSpec } from "../api";
import { coloursOf, inkOf, isExtra, isFilled, isFixed, isText, smoothly } from "../model";
import type { Session } from "../session";
import { picker, slider, wordsBox } from "./controls";

/** Text, colours and size of the picked piece. */
function TextPanel({ ed, spec, piece }: { ed: Session; spec: RenderSpec; piece: string }) {
  const { t } = useTranslation();
  const { design } = ed.s.doc;
  const shown = design.pieces[piece];
  const colours = coloursOf(spec, design);
  const isPrice = piece === "price";
  const typed = !isPrice && !isFixed(piece);
  const fillable = isFilled(piece);
  return (
    <div id="tpanel" className="tpanel">
      <label className="lbl" htmlFor="tpText" id="tpTextL" hidden={!typed}>
        {t("editor.piece.text")}
      </label>
      <input
        id="tpText"
        className="inp"
        aria-label={t("editor.piece.text")}
        hidden={!typed}
        value={design.words[piece] ?? ""}
        {...wordsBox(ed, piece)}
      />
      <p id="tpPriceNote" className="sec-t" hidden={typed}>
        {t(isFixed(piece) ? `editor.edit.${piece}` : "editor.edit.price")}
      </p>
      <div className="tp-grid">
        <label className="tp-size">
          <span>{t("editor.colour.text")}</span>{" "}
          <input
            id="tpColor"
            type="color"
            aria-label={t("editor.colour.text")}
            className="tp-color"
            value={shown.color ?? inkOf(piece, colours, design.look)}
            {...picker(ed, (value) => ({ type: "colour", piece, part: "color", value, live: true }))}
          />
        </label>
        <label className="tp-size" id="tpFillL" hidden={!fillable}>
          <span>{t("editor.colour.behind")}</span>{" "}
          <input
            id="tpFill"
            type="color"
            aria-label={t("editor.colour.behindText")}
            className="tp-color"
            value={shown.fill ?? colours.accent}
            {...picker(ed, (value) => ({ type: "colour", piece, part: "fill", value, live: true }))}
          />
        </label>
        <label className="tp-size">
          <span>{t("editor.size")}</span>{" "}
          <input
            id="tpSize"
            type="range"
            min={spec.limits.min_font_size}
            max={spec.limits.max_font_size}
            step=".1"
            value={shown.fs}
            {...slider(ed, (value) => ({ type: "fontSize", piece, value, live: true }))}
          />
        </label>
      </div>
      <button
        type="button"
        id="tpClear"
        className="btn-line sm"
        onClick={() => {
          ed.dispatch({ type: "standardColours", piece });
        }}
      >
        {t("editor.colour.standard")}
      </button>
    </div>
  );
}

/** Place, size and visible part of the photo. */
function PhotoPanel({ ed }: { ed: Session }) {
  const { t } = useTranslation();
  const { photo } = ed.s.doc.design.pieces;
  return (
    <div id="phPanel" className="tpanel">
      <label className="tp-size">
        {`${t("editor.photo.width")} `}
        <input
          id="phW"
          type="range"
          min="10"
          max="100"
          step="1"
          value={photo.w ?? 100}
          {...slider(ed, (w) => ({ type: "photo", focus: { w }, live: true }))}
        />
      </label>
      <label className="tp-size">
        {`${t("editor.photo.height")} `}
        <input
          id="phH"
          type="range"
          min="10"
          max="100"
          step="1"
          value={photo.h ?? 100}
          {...slider(ed, (h) => ({ type: "photo", focus: { h }, live: true }))}
        />
      </label>
      <p className="sec-t">{t("editor.photo.hint")}</p>
      <label className="tp-size">
        {`${t("editor.photo.zoom")} `}
        <input
          id="phZ"
          type="range"
          min="1"
          max="3"
          step="0.05"
          value={photo.zoom ?? 1}
          {...slider(ed, (zoom) => ({ type: "photo", focus: { zoom }, live: true }))}
        />
      </label>
      <label className="tp-size">
        {`${t("editor.photo.x")} `}
        <input
          id="phX"
          type="range"
          min="0"
          max="100"
          step="1"
          value={photo.fx ?? 50}
          {...slider(ed, (fx) => ({ type: "photo", focus: { fx }, live: true }))}
        />
      </label>
      <label className="tp-size">
        {`${t("editor.photo.y")} `}
        <input
          id="phY"
          type="range"
          min="0"
          max="100"
          step="1"
          value={photo.fy ?? 50}
          {...slider(ed, (fy) => ({ type: "photo", focus: { fy }, live: true }))}
        />
      </label>
      <button
        type="button"
        id="phReset"
        className="btn-line sm"
        onClick={() => {
          ed.dispatch({ type: "photoReset" });
        }}
      >
        {t("editor.photo.reset")}
      </button>
      <button
        type="button"
        id="phFill"
        className="btn-line sm"
        onClick={() => {
          ed.dispatch({ type: "photo", focus: { x: 0, y: 0, w: 100, h: 100 } });
        }}
      >
        {t("editor.photo.fill")}
      </button>
    </div>
  );
}

/** The card for the picked piece; picking one opens it and brings it into view. */
export function PieceEditor({ ed, spec }: { ed: Session; spec: RenderSpec }) {
  const { t } = useTranslation();
  const card = useRef<HTMLDetailsElement>(null);
  const piece = ed.s.phase === "done" ? ed.s.doc.selected : null;

  useEffect(() => {
    if (piece === null || !card.current) return;
    card.current.open = true;
    const timer = setTimeout(() => card.current?.scrollIntoView({ behavior: smoothly(), block: "center" }), 30);
    return () => {
      clearTimeout(timer);
    };
  }, [piece]);

  return (
    <details className="cr-card fold" id="secEdit" open ref={card}>
      <summary>{t("editor.edit")}</summary>
      <p id="noSel" className="sec-t" hidden={piece !== null}>
        {t("editor.edit.none")}
      </p>
      {piece !== null && (isText(piece) || isFixed(piece) || piece === "price") && (
        <TextPanel ed={ed} spec={spec} piece={piece} />
      )}
      {piece === "photo" && <PhotoPanel ed={ed} />}
      {piece !== null && (
        <button
          type="button"
          id="delSel"
          className="btn-line sm"
          onClick={() => {
            ed.dispatch({ type: isExtra(piece) ? "remove" : "hide", piece });
          }}
        >
          {isExtra(piece)
            ? t("editor.deleteText")
            : t("editor.hideOne", { what: t(`editor.piece.${piece}`).toLowerCase() })}
        </button>
      )}
    </details>
  );
}
