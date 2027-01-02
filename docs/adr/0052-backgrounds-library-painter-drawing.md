# ADR 0052: A background comes from the library, a painter or the app itself

Status: proposed (2026-12-31, agent, task P5-13). Becomes accepted when the owner merges the pull request.

## Context
A plan (ADR 0049) names a source, tags and a prompt for the picture behind each variant, and nothing used them. A painted picture can contain writing that nobody asked for.
There are four ready pictures, painting is free only within a daily allowance, and an ad must work with no AI at all.

## Decision
- `BackgroundService.choose` in `app/services/backgrounds.py` returns a background for each variant: a library picture that fits, else a painted one, else one drawn by code. A plan that
  asks for `procedural` gets the drawing at once. The answer says where the picture really came from.
- **Library:** a picture fits when it has the ad's tone (light or dark) and all its colour families (warm, green, cool), shows the ad's occasion if there is one, and shares the look or
  a tag. Two variants never get the same picture. "tricolour-brush" is not in the automatic library, because it looks like the flag of India; sellers can still choose it.
- **Painter:** the prompt has the planner's scene, the ad's colours in words, and an empty surface where the layout puts the product. It has no product name, price or colour code. A
  painting counts for the person's daily allowance; a failed one is given back.
- **Writing in a painting:** the router's vision task is asked. With writing the painting is dropped. If no AI can look, nothing is painted, or what was painted is dropped, and nothing more is
  painted for this plan. The same holds after a failure of the painter.
- **Drawing:** a gradient between background and surface, a few soft shapes with a little accent, and a fine grain. The same plan gives the same picture. The shapes get only as much accent as keeps a
  contrast of 4.5 with the text.
- Painted and drawn pictures are stored under `backgrounds/`, and the scene names them as `ai:<key>`, as it did for painted ones. Their row in `files` (kind `background`) comes with the ad
  that uses them, so those of variants nobody picks are cleaned up after a day.
- Painting runs inside the job that makes the variants (P5-15) and has no job kind of its own.

## Alternatives
- Tesseract to find writing: a big package in a 512 MB image, and weak on painted letters.
- Using a painting that nobody could check: sellers would publish nonsense letters.
- Drawing the procedural background with the ad each time: no file, but a later change of the drawing would change ads that are already approved.

## Consequences
- The first library has three pictures, all light and for no occasion, so most ads get a drawing until P5-14 fills it.
- The painter of the create page (moods) works as before and does not look for writing; there a person sees the picture before using it.
