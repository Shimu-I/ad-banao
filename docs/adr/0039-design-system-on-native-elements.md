# ADR 0039: The design system uses the browser's own elements

Status: proposed (2026-12-27, agent, task P4-03). Becomes accepted when the owner merges the pull request.

## Context
The new pages (P4-04 to P4-10) need dialogs, sheets, lists, tabs, messages and tooltips that work with a keyboard, a screen
reader and a phone, in English and Bangla, light and dark. The first route may weigh 250 KB gzip at most. The old pages stay
beside the new ones until P4-12 and own CSS variables such as `--bg`.

## Decision
- `Dialog` and `Sheet` are a native modal `<dialog>`: the browser keeps the focus inside, blocks the page behind, closes on
  Escape and gives the focus back. `Select` and `Checkbox` are the native controls. Tabs, tooltip and toast are small
  components of our own. No component library is added.
- Colours are `--ui-*` variables, one set per theme, given Tailwind names by `@theme`. The prefix keeps them apart from the old
  pages. Contrast is tested from the file itself, because the test browser (jsdom) does not draw.
- DM Sans and Noto Sans Bengali come from the Fontsource packages and are served by the app, for all text including headings.

## Alternatives
- Radix UI or React Aria: complete and well tested, but every widget adds code that `<dialog>` and `<select>` make unnecessary.
- Fonts from Google: another company sees every visitor, and the page waits for a second site.
- Reusing the old variable names: a change for a new page would repaint the old ones.

## Consequences
- Good: no new code in the bundle beyond our own; phones show their own select picker.
- `closedby="any"` closes a dialog on a click outside. A browser without it still has Escape and the close button.
- jsdom has no modal dialogs: tests use stand-ins (`src/test/setup.ts`), so focus is checked in a real browser (P4-04 onwards).
- An open dialog covers the toasts, so a failure inside a dialog is shown there.
- The old pages still load Google fonts; that ends with them (P4-12), and then the content policy can drop Google.
