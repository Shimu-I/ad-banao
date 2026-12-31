# ADR 0053: The job worker fills the library of backgrounds at the end of the day

Status: proposed (2026-12-31, agent, task P5-14). Becomes accepted when the owner merges the pull request.

## Context
The library has three pictures, so most ads get a drawn background (ADR 0052). Cloudflare's free allowance of 10,000 Neurons is new every day at 00:00 UTC and
what is not used is lost. Paintings were not counted anywhere for the site. The worker does one job at a time (ADR 0012), so a long job makes sellers wait.

## Decision
- A daily job `library.fill` paints backgrounds between 20:00 UTC and midnight (02:00 to 06:00 in Dhaka). A GitHub cron would run only after the go-live merge.
- **What it paints:** one theme for each of the 7 looks and 6 occasions of the playbook, 6 pictures per theme with different settings, 78 in all. The theme with the fewest comes first.
  An occasion needs no picture per look, because its colours are the background of its ads in every look. A full library costs nothing.
- **Budget:** every painting, also those of sellers, is counted per UTC day in `ai_provider_usage` as `cloudflare_paintings`. The job stops 10 paintings before
  `AI_CLOUDFLARE_DAILY_PAINTINGS` (60) and 10 calls before `AI_CLOUDFLARE_DAILY_BUDGET` (60). One painting takes about 77 Neurons, so both budgets together stay under the allowance.
  Sellers are not refused by this count; they have their own daily allowance.
- **People first:** between two pictures the job looks whether a person's job waits, and then ends for that night.
- **What is kept:** a picture with the tone it was asked for, no strong colour that was not asked for, a shape that no other picture has (a difference hash of 128 bits, 8 may
  differ), and no writing. The free checks come before the AI that looks for writing. After three misses a theme waits for another night. When the painter fails or nobody can look, the night ends.
- **Where:** the bytes are under `backgrounds/`, so an ad names them like any stored background. The row in `files` has the kind `background_library` and no workspace;
  `library_backgrounds` says what the picture suits. Marking the file as deleted takes the picture out of use.
- `AI_LIBRARY_FILL=false` switches it off. Without Cloudflare keys, or without an AI that can look at pictures, it is never queued.
- Equally good pictures take turns between ads; one plan always gets the same ones.

## Alternatives
- Count Neurons: exact only with Cloudflare's own numbers, which the API does not send with a picture.
- Look, occasion and brand colours in every combination: 49 themes, most of them with the same background colours.
- A job per picture: more rows and wake-ups, for the same wait of at most one picture.
- Off until somebody switches it on: the free allowance would be lost without a word. A server that shares its Cloudflare account with another one should switch it off, because each counts
  only its own calls.

## Consequences
- With an unused budget it takes about two nights to fill the library, and some 10 to 25 MB of storage.
- No person sees a picture before ads use it. People look at the first ones in P8-15.
- There is no page for the library; docs/07-operations.md says how to take a picture out.
