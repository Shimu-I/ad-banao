# ADR 0041: The renderer describes itself, and the editor shows its pictures

Status: proposed (2026-12-27, agent, task P4-06). Becomes accepted when the owner merges the pull request.

## Context
The create page drew the ad a second time in HTML, with its own copy of the sizes, places, font sizes, colours, limits and
background pictures. The two drawings differed: the page showed Bangla letters the renderer does not have, other line breaks and
the taka sign, so a person approved something other than the file they downloaded.

## Decision
- `GET /render/spec` gives the renderer's own constants. It needs no sign-in. Its version is a hash of its content and its ETag.
- `POST /render/preview` takes the id of a saved ad with the changes `PATCH /ads/{id}` takes, and gives a PNG of at most 600
  pixels. Price, photo and logo always come from the ad, so a client cannot name another file or price. Nothing is stored.
- A preview is drawn on the same canvas as the finished picture and only scaled down further. The golden pictures prove it.
- The editor shows the saved picture, then a preview 300 ms after the last change. The pieces on top are see-through handles;
  words can be seen in one only while someone types in it.
- One preview at a time per editor; changes made meanwhile go together into the next. The limit is 150 in five minutes per person.

## Alternatives
- Drawing previews on a smaller canvas: less work, but words wrap and shrink by whole pixels, so lines would break elsewhere.
- Sending the whole scene from the browser: it could then name any photo key and any price.
- Keeping the HTML drawing for speed: that is the second renderer this phase removes.
- A public cache for the spec: an answer may set a browser's CSRF cookie, so only the browser itself may keep it (5 minutes).

## Consequences
- Good: what the editor shows is what is downloaded, and a new colour set or size needs no change in the web app.
- A change shows after the pause plus the time to draw (0.1 to 0.7 s on a developer's computer; longer on the small free
  server). While a piece is dragged, its outline moves and the picture follows.
- Each pause in the editing now draws the ad twice: once for the preview, once for saving. P4-07 can save less often.
- Bangla words showed as empty boxes, as they always did in the file, and the page said so. Since P5-03 the renderer has fonts for them (ADR 0043).
