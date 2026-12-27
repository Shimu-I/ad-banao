/** Public API of the editor feature: other code imports only from here. */
export { drawPreview, type AdSize, type PreviewChange, type RenderSpec } from "./api";
export { MissingLettersNotice } from "./components/MissingLettersNotice";
export { RenderSpecGate } from "./components/RenderSpecGate";
export {
  buildLayout,
  computeChecks,
  CURRENCIES,
  digits,
  FIELDS,
  isExtra,
  isText,
  loadLayout,
  PIECES,
  SHORT,
  startPieces,
  stripClaims,
  SYM,
  type Lang,
  type Phase,
  type Piece,
  type Size,
  type Texts,
} from "./model";
export { createPreviewer } from "./preview";
export {
  canRedo,
  canUndo,
  editorReducer,
  MAX_UNDO,
  newEditor,
  type Corner,
  type EditorAction,
  type EditorState,
} from "./reducer";
export { editorRoutes } from "./routes";
