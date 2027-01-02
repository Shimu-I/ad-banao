# ADR 0057: Readability is measured while the ad is drawn, and only contrast blocks

Status: proposed (2027-01-01, agent, task P6-02). Becomes accepted when the owner merges the pull request.

## Context
An ad can pass every check of its facts and still have words nobody can read. People choose colours, sizes and places themselves, and the ground can be a photo or an AI
picture, so the saved scene alone does not say what is behind a word.

## Decision
- **The renderer measures, the rules judge.** `measure_scene()` draws the ad as for an export and notes for each piece with words its box, letter height, contrast with the
  pixels behind it, and how uneven these are (`app/domain/readability.py`). `verification/rules/readability.py` compares that with limits and opens no picture.
- **Six rules in the part `quality`:** contrast (WCAG 2.2: 4.5, or 3 for a bold headline, price or button), letter size per format, calm background, words on the product,
  safe zone of the format (from the playbook), and at most 20% of the picture filled with words.
- **Only `text_contrast` blocks** (allowed by the user, 2027-01-01). The other five advise: their limits are rules of thumb, and ads of our own arrangements can pass them by a little.
- **An ad that cannot be drawn is `cannot_verify`** in the contrast rule, so it is never called verified.
- `approve` names the rules that block in `details.rules` of its 409 `not_verified`.
- `RULESET_VERSION` becomes 5. The picture itself does not change, so `RENDERER_VERSION` stays 3.

## Alternatives
- Contrast from the colours in the scene: wrong as soon as the ground is a picture.
- All six block: sellers would be stopped by matters of taste, and by ads the app made itself.
- Reading the words back with OCR: that is P6-05, and it does not say why something cannot be read.

## Consequences
- Each check draws the ad once more, in the same turn as other drawings.
- Ads checked before keep their result; a new check can refuse an ad that passed earlier.
- The old story arrangement has its button in the part the platform covers, so those ads get advice.
- The limits are constants in the code; changing one needs a higher `RULESET_VERSION`.
