# ADR 0050: Designed ads have their own compositor and name their design

Status: proposed (2026-12-31, agent, task P5-11). Becomes accepted when the owner merges the pull request.

## Context
A plan (ADR 0049) chooses one of eight arrangements, a palette and a font pair. The renderer knew one arrangement and five colour templates. Ads that sellers have
approved must keep their picture, and words must stay readable when a picture is behind them.

## Decision
- `app/rendering/compositor.py` draws designed ads, `render.py` goes on drawing the older ones. Both share the page, the seller's own placement and the text fitting
  (`fitting.py`). `drawing.py` picks one: a scene with `design` is a designed ad.
- The scene keeps the ids of the choices, the version of the playbook, the five colours and the slots that are used. The places come from the playbook, whose versions
  never change. `app/ai/planner/scene.py` makes the scene from a plan.
- Which pieces are shown follows the goal's order and the reading level: needed pieces always, optional ones while there is room.
- Text shrinks to 55% of its size, then breaks or is cut. A price only shrinks. It has the accent colour where that has a contrast of 4.5, else the text's colour.
- A scrim lies behind a text when a square of about a letter's size behind it has less contrast than 4.5. It has the surface colour, for which the palette engine promises
  4.5, and only the strength that is needed. It spares the photo, and the seller can turn it off with `panel`.
- A photo with clear parts counts as a cutout: it is shown whole, stands on the lower edge of its box, and has an edge of one to two soft pixels. Other photos are cropped
  as before. A soft ellipse lies under a cutout and under a photo that touches no edge of the ad.

## Alternatives
- One renderer for both: every rule would ask which kind it draws, and the old pictures could change by accident.
- Copying the places into each scene: safe, but bigger, and the versions of the playbook already never change.
- Always a panel behind the words, as in older ads: it hides backgrounds that are calm enough.
- Measuring the average behind a text: a dark stripe behind one word would not be seen.

## Consequences
- `RENDERER_VERSION` is 3. The older golden pictures are the same as before; 33 new ones were added.
- No page makes designed ads before P5-15. Until then the checks do not read `badge` and `contact`, the API's layout does not accept them, and `/render/spec` does not list the
  arrangements. P5-15 has to add all three.
- A slot without content stays empty; the other pieces do not move up.
