/* What can be done to an ad, as one pure function: the same state and action always give the same new state, and nothing
here knows about the page, the pointer or the server. */

import type { AdSize, RenderSpec } from "./api";
import { isExtra, startPieces, withFontSize, type Look, type Piece, type Pieces, type Texts } from "./model";

/** How many steps can be taken back. */
export const MAX_UNDO = 50;

/** Everything about an ad that can be edited, and so undone. The price is a fact of the product and is not here. */
export interface AdDesign {
  size: AdSize;
  /** How it was designed, for an ad picked from suggestions: its places and colours take that of the colour set. */
  look?: Look;
  /** The key of the colour set. */
  template: string;
  /** The key of the background picture, "ai:..." for one an AI painted; null for the plain colour. */
  background: string | null;
  /** Whether the product is shown without its background. */
  cutout?: boolean;
  /** The colour of the ad when it is not the one of the colour set. */
  adColour: string | null;
  /** Whether a solid panel lies behind the words. */
  panel: boolean;
  pieces: Pieces;
  words: Texts;
}

/** The ad being edited and the way back. */
export interface EditorState {
  /** Limits and starting places, as the server's renderer has them. */
  spec: RenderSpec;
  design: AdDesign;
  /** The piece that is picked. */
  selected: string | null;
  /** The designs one can go back and forward to; `design` differs from `steps[step]` only during a live change. */
  steps: AdDesign[];
  step: number;
}

/** A corner of a piece: top or bottom, left or right. */
export type Corner = "tl" | "tr" | "bl" | "br";

/** The photo's place and the part of it that shows. */
export type PhotoFocus = Partial<Pick<Piece, "x" | "y" | "w" | "h" | "fx" | "fy" | "zoom">>;

/** `live` marks one part of a change still going on (a drag, a slider, typing): it becomes a step with "settle". */
interface Live {
  live?: boolean;
}

/** All that can happen to the ad. Places and distances are percentages of it. */
export type EditorAction =
  | { type: "open"; design: AdDesign }
  | { type: "select"; piece: string | null }
  | { type: "settle" }
  | { type: "cancel" }
  | { type: "undo" }
  | { type: "redo" }
  | ({ type: "move"; piece: string; x: number; y: number } & Live)
  | ({ type: "nudge"; piece: string; dx: number; dy: number } & Live)
  | ({
      type: "resize";
      piece: string;
      corner: Corner;
      /** The piece when the drag began; `dx` and `dy` count from there. */
      from: Piece;
      /** Its size on the screen then; the photo's own size says it already. */
      box?: { w: number; h: number };
      dx: number;
      dy: number;
    } & Live)
  | ({ type: "text"; piece: string; value: string } & Live)
  | { type: "words"; words: Texts }
  | ({ type: "colour"; piece: string; part: "color" | "fill"; value: string } & Live)
  | { type: "standardColours"; piece: string }
  | ({ type: "fontSize"; piece: string; value: number } & Live)
  | { type: "hide"; piece: string }
  | { type: "show"; piece: string }
  | { type: "addText"; piece: string; words: string }
  | { type: "remove"; piece: string }
  | ({ type: "photo"; focus: PhotoFocus } & Live)
  | { type: "photoReset" }
  | { type: "template"; template: string }
  | { type: "size"; size: AdSize }
  | { type: "background"; background: string | null }
  | { type: "cutout"; on: boolean }
  | ({ type: "adColour"; value: string | null } & Live)
  | { type: "panel"; on: boolean };

type Limits = RenderSpec["limits"];

const clamp = (value: number, low: number, high: number) => Math.max(low, Math.min(high, value));
/** The width and height of the photo; every ad has both. */
const sides = (photo: Piece): [number, number] => [photo.w ?? 100, photo.h ?? 100];
const same = (a: AdDesign, b: AdDesign) => a === b || JSON.stringify(a) === JSON.stringify(b);

/** An ad with its pieces in their starting places and no words yet. */
export function newEditor(spec: RenderSpec, size: AdSize, template: string): EditorState {
  const design: AdDesign = {
    size,
    template,
    background: null,
    adColour: null,
    panel: true,
    pieces: startPieces(spec, size),
    words: { headline: "", tagline: "", button: "", desc: "" },
  };
  return { spec, design, selected: null, steps: [design], step: 0 };
}

/** Whether "undo" would change anything; a change that is still live can be taken back too. */
export const canUndo = (state: EditorState) => state.step > 0 || !same(state.design, state.steps[state.step]);

/** Whether "redo" would change anything. */
export const canRedo = (state: EditorState) => state.step < state.steps.length - 1;

/** What has a height stays whole on the ad, such as the photo; other pieces may reach over the edge, as far as the server allows. */
function placed(name: string, piece: Piece, x: number, y: number, limits: Limits): Piece {
  const [width, height] = sides(piece);
  const whole = name === "photo" || piece.h !== undefined;
  const right = whole ? 100 - width : limits.max_position;
  const bottom = whole ? 100 - height : limits.max_position;
  return { ...piece, x: clamp(x, 0, Math.max(0, right)), y: clamp(y, 0, Math.max(0, bottom)) };
}

/** One side of the photo after one of its ends was dragged; the other end stays where it was. */
function stretched(start: number, length: number, delta: number, farEnd: boolean, least: number): [number, number] {
  if (farEnd) return [start, clamp(length + delta, least, 100 - start)];
  const moved = clamp(start + delta, 0, Math.max(0, start + length - least));
  return [moved, start + length - moved];
}

function resized(action: Extract<EditorAction, { type: "resize" }>, piece: Piece, limits: Limits): Piece {
  const { corner, from, dx, dy, box } = action;
  const right = corner.endsWith("r");
  const bottom = corner.startsWith("b");
  if (action.piece === "photo") {
    const [width, height] = sides(from);
    const [x, w] = stretched(from.x, width, dx, right, limits.min_photo_size);
    const [y, h] = stretched(from.y, height, dy, bottom, limits.min_photo_size);
    return { ...piece, x, y, w, h };
  }
  if (!box || box.w <= 0 || !from.fs) return piece;
  // Words keep their shape: the letters grow with the width.
  const factor = clamp(
    (box.w + (right ? dx : -dx)) / box.w,
    limits.min_font_size / from.fs,
    limits.max_font_size / from.fs,
  );
  return {
    ...withFontSize({ ...piece, fs: from.fs, h: from.h }, from.fs * factor),
    ...(from.w ? { w: clamp(from.w * factor, limits.min_text_width, 100) } : {}),
    x: right ? from.x : Math.max(0, from.x - box.w * (factor - 1)),
    y: bottom ? from.y : Math.max(0, from.y - box.h * (factor - 1)),
  };
}

function focused(piece: Piece, focus: PhotoFocus, limits: Limits): Piece {
  const next = { ...piece, ...focus };
  if (next.fx !== undefined) next.fx = clamp(next.fx, 0, 100);
  if (next.fy !== undefined) next.fy = clamp(next.fy, 0, 100);
  if (next.zoom !== undefined) next.zoom = clamp(next.zoom, 1, limits.max_zoom);
  const [width, height] = sides(next);
  next.w = clamp(width, limits.min_photo_size, 100);
  next.h = clamp(height, limits.min_photo_size, 100);
  return next;
}

function without<T extends object>(from: T, ...keys: string[]): T {
  return Object.fromEntries(Object.entries(from).filter(([key]) => !keys.includes(key))) as T;
}

/** A change to one piece that is on the ad. */
function changedPiece(piece: Piece, action: EditorAction, limits: Limits): Piece {
  switch (action.type) {
    case "move":
      return placed(action.piece, piece, action.x, action.y, limits);
    case "nudge":
      return placed(action.piece, piece, piece.x + action.dx, piece.y + action.dy, limits);
    case "resize":
      return resized(action, piece, limits);
    case "colour":
      return { ...piece, [action.part]: action.value };
    case "standardColours":
      return without(piece, "color", "fill");
    case "fontSize":
      return withFontSize(piece, clamp(action.value, limits.min_font_size, limits.max_font_size));
    case "hide":
      return { ...piece, hidden: true };
    case "show":
      return without(piece, "hidden");
    case "photo":
      return focused(piece, action.focus, limits);
    default: // photoReset
      return without(piece, "fx", "fy", "zoom");
  }
}

function addedText(design: AdDesign, name: string, words: string, limits: Limits): AdDesign {
  if (Object.keys(design.pieces).filter(isExtra).length >= limits.max_extras) return design;
  return {
    ...design,
    pieces: { ...design.pieces, [name]: { x: 10, y: 88, w: 40, fs: 2.6 } },
    words: { ...design.words, [name]: words },
  };
}

/** The ad after the action; the very same object when the action does not touch it. */
function changedDesign(design: AdDesign, action: EditorAction, spec: RenderSpec): AdDesign {
  switch (action.type) {
    case "text":
      return { ...design, words: { ...design.words, [action.piece]: action.value } };
    case "words":
      return { ...design, words: { ...design.words, ...action.words } };
    case "addText":
      return addedText(design, action.piece, action.words, spec.limits);
    case "remove":
      if (!isExtra(action.piece)) return design; // the other pieces are part of every ad: they can be hidden
      return {
        ...design,
        pieces: without(design.pieces, action.piece),
        words: without(design.words, action.piece),
      };
    case "template": {
      const pieces = Object.entries(design.pieces).map(([name, piece]) => [name, without(piece, "color")]);
      return { ...design, template: action.template, pieces: Object.fromEntries(pieces) as Pieces };
    }
    case "size":
      return { ...design, size: action.size, pieces: startPieces(spec, action.size, design.look) };
    case "background":
      return { ...design, background: action.background };
    case "cutout":
      return { ...design, cutout: action.on };
    case "adColour":
      return { ...design, adColour: action.value };
    case "panel":
      return { ...design, panel: action.on };
    default: {
      const name = "piece" in action ? action.piece : "photo";
      if (name === null || !(name in design.pieces)) return design;
      const piece = changedPiece(design.pieces[name], action, spec.limits);
      return { ...design, pieces: { ...design.pieces, [name]: piece } };
    }
  }
}

/** Make the live change, if there is one, a step to go back to. */
function settled(state: EditorState): EditorState {
  const { design, steps, step } = state;
  if (same(design, steps[step])) return state;
  const kept = [...steps.slice(0, step + 1), design].slice(-(MAX_UNDO + 1));
  return { ...state, steps: kept, step: kept.length - 1 };
}

/** Show one of the steps; a piece that is not on it cannot stay picked. */
function goTo(state: EditorState, step: number): EditorState {
  if (step < 0 || step >= state.steps.length) return state;
  const design = state.steps[step];
  const { selected } = state;
  const gone = selected !== null && (!(selected in design.pieces) || design.pieces[selected].hidden);
  return { ...state, design, step, selected: gone ? null : selected };
}

/** What is picked after a change. */
function pickedAfter(state: EditorState, action: EditorAction, design: AdDesign): string | null {
  if (action.type === "size") return null;
  if (action.type === "addText" && action.piece in design.pieces) return action.piece;
  const leaves = action.type === "hide" || action.type === "remove";
  return leaves && action.piece === state.selected ? null : state.selected;
}

/** The editor's state after an action. Returns the same state when the action changes nothing. */
export function editorReducer(state: EditorState, action: EditorAction): EditorState {
  switch (action.type) {
    case "open":
      return { ...state, design: action.design, selected: null, steps: [action.design], step: 0 };
    case "select":
      return action.piece === state.selected ? state : { ...state, selected: action.piece };
    case "settle":
      return settled(state);
    case "cancel":
      return same(state.design, state.steps[state.step]) ? state : goTo(state, state.step);
    case "undo": {
      const from = settled(state);
      return goTo(from, from.step - 1);
    }
    case "redo": {
      const from = settled(state);
      return goTo(from, from.step + 1);
    }
    default: {
      const live = "live" in action && action.live === true;
      const from = live ? state : settled(state); // a change that was still live is a step of its own
      const design = changedDesign(from.design, action, state.spec);
      if (same(design, from.design)) return from;
      const next = { ...from, design, selected: pickedAfter(from, action, design) };
      return live ? next : settled(next);
    }
  }
}
