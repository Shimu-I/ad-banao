import { useEffect, useRef } from "react";

import type { RenderSpec } from "../api";
import { isExtra, isText, PIECES, smoothly, templateOf } from "../model";
import type { Session } from "../session";
import { picker, slider, wordsBox } from "./controls";

/** Text, colours and size of the picked piece. */
function TextPanel({ ed, spec, piece }: { ed: Session; spec: RenderSpec; piece: string }) {
  const { design } = ed.s.doc;
  const shown = design.pieces[piece];
  const template = templateOf(spec, design.template);
  const isPrice = piece === "price";
  const fillable = isPrice || piece === "button";
  return (
    <div id="tpanel" className="tpanel">
      <label className="lbl" htmlFor="tpText" id="tpTextL" hidden={isPrice}>
        Text
      </label>
      <input
        id="tpText"
        className="inp"
        aria-label="Text"
        hidden={isPrice}
        value={design.words[piece] ?? ""}
        {...wordsBox(ed, piece)}
      />
      <p id="tpPriceNote" className="sec-t" hidden={!isPrice}>
        Change the price in Product info, or double-click it on the ad.
      </p>
      <div className="tp-grid">
        <label className="tp-size">
          <span>Text colour</span>{" "}
          <input
            id="tpColor"
            type="color"
            aria-label="Text colour"
            className="tp-color"
            value={shown.color ?? (fillable ? template.background : template.text)}
            {...picker(ed, (value) => ({ type: "colour", piece, part: "color", value, live: true }))}
          />
        </label>
        <label className="tp-size" id="tpFillL" hidden={!fillable}>
          <span>Colour behind it</span>{" "}
          <input
            id="tpFill"
            type="color"
            aria-label="Colour behind the text"
            className="tp-color"
            value={shown.fill ?? template.accent}
            {...picker(ed, (value) => ({ type: "colour", piece, part: "fill", value, live: true }))}
          />
        </label>
        <label className="tp-size">
          <span>Size</span>{" "}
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
        Use the standard colours
      </button>
    </div>
  );
}

/** Place, size and visible part of the photo. */
function PhotoPanel({ ed }: { ed: Session }) {
  const { photo } = ed.s.doc.design.pieces;
  return (
    <div id="phPanel" className="tpanel">
      <label className="tp-size">
        {"Width "}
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
        {"Height "}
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
      <p className="sec-t">Drag the photo on the ad to move it, or use these. Zoom in to show the face.</p>
      <label className="tp-size">
        {"Zoom "}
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
        {"Left / right "}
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
        {"Up / down "}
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
        Reset photo position
      </button>
      <button
        type="button"
        id="phFill"
        className="btn-line sm"
        onClick={() => {
          ed.dispatch({ type: "photo", focus: { x: 0, y: 0, w: 100, h: 100 } });
        }}
      >
        Photo fills the whole ad
      </button>
    </div>
  );
}

/** The card for the picked piece; picking one opens it and brings it into view. */
export function PieceEditor({ ed, spec }: { ed: Session; spec: RenderSpec }) {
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
      <summary>Edit the selected piece</summary>
      <p id="noSel" className="sec-t" hidden={piece !== null}>
        Click a piece on the ad or in the list above.
      </p>
      {piece !== null && (isText(piece) || piece === "price") && <TextPanel ed={ed} spec={spec} piece={piece} />}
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
          {isExtra(piece) ? "Delete this text" : `Hide ${PIECES[piece].toLowerCase()}`}
        </button>
      )}
    </details>
  );
}
