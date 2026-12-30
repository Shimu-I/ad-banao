/* What the pointer and the keyboard do on the ad: pick, drag, resize, nudge, hide, and type straight into a piece. */

import { flushSync } from "react-dom";

import type { Piece } from "./model";
import type { Corner, EditorAction } from "./reducer";
import type { FormField, SessionState } from "./session";

/** A piece being dragged, or resized by one of its corners. */
interface Drag {
  piece: string;
  corner: Corner | null;
  from: Piece;
  /** The size of the piece on the screen, in percent of the ad. */
  box: { w: number; h: number };
  canvas: DOMRect;
  sx: number;
  sy: number;
  moved: boolean;
}
/** The photo being pushed about inside its frame; `ex` and `ey` are the pixels that do not show. */
interface Pan {
  sx: number;
  sy: number;
  fx: number;
  fy: number;
  ex: number;
  ey: number;
  moved: boolean;
}

const DRAG_START = 3; // pixels: a finger is never quite still, and a tap is not a drag
const DOUBLE_TAP = 450; // milliseconds between two taps
const NUDGE = 1; // percent of the ad for each press of an arrow key
const BIG_NUDGE = 10; // the same with Shift

const TYPED_IN = "[contenteditable=true],[contenteditable=plaintext-only]";

/** What {@link createOnAd} uses of the session. */
interface OnAdOptions {
  s: SessionState;
  /** Change the ad without saving it yet. */
  apply: (action: EditorAction) => boolean;
  /** Change the ad and save it after the pause. */
  dispatch: (action: EditorAction) => void;
  edited: (silent?: boolean) => void;
  settle: () => void;
  undo: () => void;
  redo: () => void;
  formInput: (field: FormField, value: string) => void;
  paint: () => void;
  /** Ask for a new picture of the ad. */
  preview: () => void;
}

/** The handlers of the canvas, and the keys that work on the whole page. */
export function createOnAd({ s, apply, dispatch, edited, settle, undo, redo, formInput, paint, preview }: OnAdOptions) {
  let drag: Drag | null = null;
  let pan: Pan | null = null;
  let lastTap: { k: string; t: number } | null = null;
  const select = (piece: string | null) => {
    dispatch({ type: "select", piece });
  };

  function pointerDown(e: PointerEvent, canvas: HTMLElement) {
    if (s.phase !== "done") return;
    const target = e.target as HTMLElement;
    if (target.closest(TYPED_IN)) return;
    if (s.typingIn && document.activeElement instanceof HTMLElement) document.activeElement.blur();
    apply({ type: "settle" }); // an interrupted drag takes back only itself
    const handle = target.closest<HTMLElement>("[data-c]");
    const el = target.closest<HTMLElement>("[data-el]");
    const frame = target.closest<HTMLElement>("[data-photo]");
    const { design, selected } = s.doc;
    const held = el ?? (handle ? frame : null);
    if (!held) {
      if (frame && selected === "photo") startPan(e, frame);
      if (pan) hold(e, canvas);
      else select(frame ? "photo" : null);
      return;
    }
    const piece = el?.dataset.el ?? "photo";
    const seen = held.getBoundingClientRect();
    const r = canvas.getBoundingClientRect();
    drag = {
      piece,
      corner: (handle?.dataset.c as Corner | undefined) ?? null,
      from: design.pieces[piece],
      box: { w: (seen.width / r.width) * 100, h: (seen.height / r.height) * 100 },
      canvas: r,
      sx: e.clientX,
      sy: e.clientY,
      moved: false,
    };
    hold(e, canvas);
    select(piece);
  }
  function hold(e: PointerEvent, canvas: HTMLElement) {
    canvas.setPointerCapture(e.pointerId);
    e.preventDefault();
  }
  /** Push the photo about inside its frame, once its own size is known. */
  function startPan(e: PointerEvent, frame: HTMLElement) {
    const im = document.getElementById("thumb")?.querySelector("img"); // the same photo, whose own size the picture does not tell
    if (!im || !im.naturalWidth) return;
    const r = frame.getBoundingClientRect();
    const { fx = 50, fy = 50, zoom = 1 } = s.doc.design.pieces.photo;
    const ratio = Math.max(r.width / im.naturalWidth, r.height / im.naturalHeight) * zoom;
    pan = {
      sx: e.clientX,
      sy: e.clientY,
      fx,
      fy,
      ex: im.naturalWidth * ratio - r.width,
      ey: im.naturalHeight * ratio - r.height,
      moved: false,
    };
  }
  function pointerMove(e: PointerEvent) {
    const held = pan ?? drag;
    if (!held) return;
    const dx = e.clientX - held.sx,
      dy = e.clientY - held.sy;
    if (!held.moved && Math.hypot(dx, dy) < DRAG_START) return;
    held.moved = true;
    if (pan) {
      const fx = pan.ex > 1 ? pan.fx - (dx / pan.ex) * 100 : pan.fx,
        fy = pan.ey > 1 ? pan.fy - (dy / pan.ey) * 100 : pan.fy;
      apply({ type: "photo", focus: { fx, fy }, live: true });
    } else if (drag) {
      const { piece, corner, from, box, canvas } = drag;
      const by = { dx: (dx / canvas.width) * 100, dy: (dy / canvas.height) * 100 };
      apply(
        corner
          ? { type: "resize", piece, corner, from, box, ...by, live: true }
          : { type: "move", piece, x: from.x + by.dx, y: from.y + by.dy, live: true },
      );
    }
    preview(); // saved when it is let go
    paint();
  }
  function pointerUp() {
    const held = pan ?? drag;
    const tapped = drag && !drag.moved && !drag.corner ? drag.piece : null;
    pan = null;
    drag = null;
    if (held?.moved) {
      apply({ type: "settle" });
      edited();
    } else if (tapped && tapped !== "photo") {
      // two quick taps on a piece: type straight into it, like Canva
      const now = Date.now();
      const again = lastTap && lastTap.k === tapped && now - lastTap.t < DOUBLE_TAP;
      lastTap = again ? null : { k: tapped, t: now };
      if (again)
        setTimeout(() => {
          startEdit(tapped);
        }, 0);
    }
  }
  /** The system took the pointer away (a call, a gesture): the piece goes back to where it was. */
  function pointerCancel() {
    const moved = (pan ?? drag)?.moved;
    pan = null;
    drag = null;
    if (!moved) return;
    apply({ type: "cancel" });
    preview();
    paint();
  }

  /* ---------- the keyboard ---------- */
  function keyDown(e: KeyboardEvent) {
    const target = e.target as HTMLElement;
    if (target.closest(TYPED_IN)) return;
    const piece =
      target.closest<HTMLElement>("[data-el]")?.dataset.el ?? (target.closest("[data-photo]") ? "photo" : null);
    if (!piece) return;
    if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      flushSync(() => {
        dispatch({ type: "hide", piece });
      });
      document.querySelector<HTMLElement>(`[data-vis="${piece}"]`)?.focus(); // Show, so the same key press can be undone
      return;
    }
    const by = e.shiftKey ? BIG_NUDGE : NUDGE;
    const way = ({ ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] } as const)[
      e.key as "ArrowLeft"
    ] as readonly [number, number] | undefined;
    if (way) {
      e.preventDefault();
      apply({ type: "select", piece });
      dispatch({ type: "nudge", piece, dx: way[0] * by, dy: way[1] * by, live: true });
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault(); // Space would scroll the page
      select(piece);
    }
  }
  /** A held arrow key is one undo step. */
  function keyUp(e: KeyboardEvent) {
    if (e.key.startsWith("Arrow") && !(e.target as HTMLElement).closest(TYPED_IN)) settle();
  }
  /** Ctrl or Cmd with Z and Y, anywhere on the page but in a box one types in: that has its own undo. */
  function shortcut(e: KeyboardEvent) {
    if (!(e.ctrlKey || e.metaKey) || e.altKey || s.phase !== "done") return;
    const { target } = e;
    const text =
      "input:not([type=range],[type=color],[type=checkbox],[type=file]),textarea,select,dialog,[role=dialog]";
    if (target instanceof Element && target.closest(`${text},${TYPED_IN}`)) return;
    const key = e.key.toLowerCase();
    if (key !== "z" && key !== "y") return;
    e.preventDefault();
    if (key === "y" || e.shiftKey) redo();
    else undo();
  }

  /* double-click a piece to type straight into it */
  function startEdit(k: string) {
    if (s.phase !== "done") return;
    flushSync(() => {
      select(k);
    });
    const sp = document.querySelector<HTMLElement>(`#canvas [data-ed="${k}"]`);
    if (!sp) return;
    s.typingIn = true;
    const price = s.form.price;
    apply({ type: "settle" }); // what is typed now is a step of its own
    sp.contentEditable = "plaintext-only";
    if (sp.contentEditable !== "plaintext-only") sp.contentEditable = "true";
    sp.style.cursor = "text";
    sp.style.outline = "none";
    const box = sp.parentElement as HTMLElement;
    box.style.userSelect = "text";
    sp.focus();
    const rg = document.createRange();
    rg.selectNodeContents(sp);
    const sl = getSelection();
    sl?.removeAllRanges();
    sl?.addRange(rg);
    let done = false;
    const finish = (keep: boolean) => {
      if (done) return;
      done = true;
      s.typingIn = false;
      if (!keep) {
        if (k === "price") s.form.price = price;
        else apply({ type: "cancel" });
      }
      sp.contentEditable = "false";
      box.style.userSelect = "";
      s.editGen++; // the typed-in text node is replaced by a fresh one
      apply({ type: "settle" });
      edited(!keep); // also when the old words are back: the typed ones may have been saved meanwhile
    };
    sp.addEventListener("input", () => {
      const t = sp.textContent || "";
      if (k === "price") {
        formInput("price", t.replace(/[০-৯]/g, (d) => String("০১২৩৪৫৬৭৮৯".indexOf(d))).replace(/[^0-9.,]/g, ""));
      } else apply({ type: "text", piece: k, value: t, live: true });
      edited(true);
    });
    sp.addEventListener("keydown", (ev) => {
      ev.stopPropagation();
      if (ev.key === "Enter") {
        ev.preventDefault();
        finish(true);
      } else if (ev.key === "Escape") {
        ev.preventDefault();
        finish(false);
      }
    });
    sp.addEventListener("blur", () => {
      finish(true);
    });
  }

  /** Listen on the ad for all pieces at once: the pieces are the buttons, the ad only hears what happens to them. */
  function listen(canvas: HTMLElement | null) {
    const listeners = new AbortController();
    const { signal } = listeners;
    const down = (e: PointerEvent) => {
      if (canvas) pointerDown(e, canvas);
    };
    canvas?.addEventListener("pointerdown", down, { signal });
    canvas?.addEventListener("pointermove", pointerMove, { signal });
    canvas?.addEventListener("pointerup", pointerUp, { signal });
    canvas?.addEventListener("pointercancel", pointerCancel, { signal });
    canvas?.addEventListener("keydown", keyDown, { signal });
    canvas?.addEventListener("keyup", keyUp, { signal });
    return () => {
      listeners.abort();
    };
  }

  return { listen, shortcut };
}
