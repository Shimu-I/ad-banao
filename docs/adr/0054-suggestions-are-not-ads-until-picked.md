# ADR 0054: Three suggestions for a brief are not ads until one is picked

Status: proposed (2026-12-31, agent, task P5-15). Becomes accepted when the owner merges the pull request.

## Context
The planner (ADR 0049), the compositor (ADR 0050) and the backgrounds (ADR 0052) are there, but no page uses them. A seller should get three ads for a brief with the reasons, and use one. What is
not used has to go after 24 hours. An ad needs a current version and shows up in the gallery, in the backup and in the numbers, and versions never change (ADR 0011).

## Decision
- **One job** (`ad.variants`, `POST /briefs/{id}/variants`) plans, finds the backgrounds and draws. `VariantService` does it, with no transaction open while an AI or the renderer works.
- **A table of their own:** the three are rows of `ad_variants` with their scene and picture. They are in no gallery and no backup. The plan stays in `design_specs`.
- **A pick copies** the scene and the picture as they are into version 1 of a new draft, with its `design_spec_id`; nothing is drawn again, so the seller gets what they saw. Picking the same one
  again gives the same ad; another one becomes another ad. Later versions keep the link to the design. The ad is checked and approved like any other.
- **24 hours:** older suggestions are not found any more. A daily job (`variants.discard`) deletes them an hour later, with the plans no ad was made from, and marks pictures that nothing else
  shows; the clean-up of the files deletes those after its week (ADR 0029). The latest set is shown; an older one can be picked until then.
- **Numbers:** `ad_events` gets `picked`, in the place of `created`, with the variant, layout, writer and background; and `regenerated`, which is about a brief because there is no ad yet. An event
  is about an ad with its version, or about a brief (CHECK).
- **Limits:** 20 sets a day per person (`AI_VARIANTS_DAILY_LIMIT`), counted like the AI backgrounds; a refusal or a failure costs nothing.
- **Honest reasons:** the plan gives its reason for a background before anybody looks for one. When it came from elsewhere, that reason is left out and the page says where it came from.
- **Checks** read the badge and the contact too. The words may repeat the offer of the ad's brief as it is now, and the contact has to be the brand's (`RULESET_VERSION` 4).
- **Editor:** badge and contact can be moved, coloured and hidden. Their words come from the offer, the price and the brand, so they cannot be typed. `GET /render/spec` lists the arrangements next
  to the one for older ads. Bigger letters get a higher place.

## Alternatives
- Three draft ads, two deleted later: they would show up everywhere, and deleting ads is something only a person does.
- Keep only the plan and draw at the pick: slower, and the picture could differ from what was shown.
- One job for each variant: three waits and three failures to explain, for the same AI call.

## Consequences
- Up to 60 pictures a day per person are stored for about 8 days. As long as `STORAGE_GC_DELETE` is false (its default), the clean-up only logs them and they stay, so it should be switched on at
  go-live. The daily limit can be lowered too.
- The create page still makes ads the old way, without a brief.
- An ad whose brief changes its offer afterwards can fail its next check; that is meant.
