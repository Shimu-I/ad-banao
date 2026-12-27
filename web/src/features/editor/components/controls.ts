import type { Session } from "../session";
import type { EditorAction } from "../reducer";

/** A slider: every movement shows at once, and letting go makes one undo step. */
export const slider = (ed: Session, change: (value: number) => EditorAction) => ({
  onInput: (event: { currentTarget: HTMLInputElement }) => {
    ed.dispatch(change(Number(event.currentTarget.value)));
  },
  onChange: () => undefined, // React asks for it beside `value`; onInput has done the work
  onPointerUp: ed.settle,
  onKeyUp: ed.settle,
});

/** A colour box: every colour tried shows at once, and leaving the box makes one undo step. */
export const picker = (ed: Session, change: (value: string) => EditorAction) => ({
  onInput: (event: { currentTarget: HTMLInputElement }) => {
    ed.dispatch(change(event.currentTarget.value));
  },
  onChange: () => undefined,
  onBlur: ed.settle,
});

/** A text box for the words of one piece: leaving the box makes one undo step. */
export const wordsBox = (ed: Session, piece: string) => ({
  onChange: (event: { target: { value: string } }) => {
    ed.dispatch({ type: "text", piece, value: event.target.value, live: true });
  },
  onBlur: ed.settle,
});
