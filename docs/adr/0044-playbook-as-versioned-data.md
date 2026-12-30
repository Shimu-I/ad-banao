# ADR 0044: The playbook is versioned data, checked by our own models

Status: proposed (2026-12-29, agent, task P5-04). Becomes accepted when the owner merges the pull request.

## Context
The planner (P5-10) has to choose an ad's look, layout and button from tested options, with an AI or without one. The team wants to read and review those
options like code, and an old design has to be drawn with the options it was made with. The content follows the team doc "AdBanao: creative intelligence plan".

## Decision
- `app/ai/playbook/v1.json` holds 7 segments, 6 goals, 8 archetypes with a layout for each of the 4 sizes, 6 type pairs, 7 looks, 6 occasions, the palette and
  copy rules, and the safe zones. Entries name each other by id.
- Pydantic models (`model.py`) say what a file must contain and check every reference: ids, fonts and their weights, slots, safe zones, button lengths.
  `loader.py` reads a version once. The app loads the current one at start-up, and a mistake stops the start.
- `schema.json` is written from the models (`python -m app.ai.playbook.loader`), for editors and reviewers. CI checks each file against it.
- A version never changes: `tests/goldens/versions.json` keeps its fingerprint. A change is a new file and a higher `PLAYBOOK_VERSION`, kept with each design.
- Segments steer the look and the tone, never what an ad says about people.

## Alternatives
- A hand-written JSON Schema checked at run time: a new package in the image, a second copy of the models, and it cannot check references.
- Tables in the database: reviews and tests of the content would be harder, and nobody edits it while the app runs.

## Consequences
- The renderer still has its one arrangement. P5-11 draws the archetypes, P5-05 uses the palette rules, P5-07 and P5-10 the segments and goals.
- The plan names a collage of three photos, but a product has one photo, so "big price" and "calm and spacious" fill the list. It also allows mixed Bangla and
  English in Latin letters; ads have only `en` and `bn`, so version 1 does not.
- A person has to review the choices and the Bangla (P8-15). Corrections make version 2.
