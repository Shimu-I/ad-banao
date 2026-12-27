# ADR 0042: Every change to an ad in the editor goes through one pure reducer

Status: proposed (2026-12-28, P4-07)

## Context

The create page changed the ad in place from about thirty spots and kept its own undo list of JSON copies. Each spot had to
remember to add an undo step, cancel the approval and start the save. Undo went back 10 steps and had no keys.

## Decision

- `editorReducer(state, action)` in `web/src/features/editor/reducer.ts` is the only code that changes an ad while it is
  edited. It knows nothing about the page, the pointer or the server. Limits and starting places come from the render spec.
- The state holds the design (what undo covers), the picked piece and up to 50 steps back. The price is a fact of the
  product, not part of the design, so undo never changes it.
- An action marked `live` is one part of a change still going on: a drag, a slider, typing, a held arrow key. `settle` makes
  all its parts one step; `cancel` takes them back. Any other change settles first, so nothing is lost or merged.
- `dispatch` in the page's session (`web/src/features/editor/session.ts`) is the one place that cancels the approval, asks for a
  preview and starts the save when the design changed.
- The draft is saved 1.5 s after the last change, when the tab is hidden and when the page is left. Each save is a new version.

## Alternatives

- React state (`useReducer`): saves, checks and downloads overlap in time and each must read the newest state, which a
  value captured by a render is not.
- A state library: one more package for one page.

## Consequences

- Every rule about pieces is tested without a page.
- An added text that is hidden is not saved, as before: the API has no field for it. Undo and Show bring it back until the
  page is closed.
- Closing the browser within 1.5 s of a change can still lose it, when the browser drops the last request.
