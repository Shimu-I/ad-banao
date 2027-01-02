# ADR 0058: A false discount or an offer that is over blocks; an old logo is advice

Status: proposed (2027-01-01, agent, task P6-03). Becomes accepted when the owner merges the pull request.

## Context
The checks compared the price, looked for numbers nobody entered, and knew neither whether a discount fits the prices, nor whether the offer still runs, nor whether the logo is
the brand's. Claims were found in English only; the planner had its own list for Bangla, which the checks of an ad did not use.

## Decision
- **`offer_maths` (blocks):** with two prices, each "N% off" in the words, in both languages and kinds of digits, must be the real discount within one point. A percentage of the
  offer in the seller's brief is left alone: it can be about something else ("50% off the second bottle").
- **`offer_running` (blocks):** the last day in the ad's brief is not before today in UTC. That is never ahead of the day in Bangladesh, so an offer that ends today still runs.
- **`logo_matches` (advises):** the ad has the brand's logo of today, it is in storage, its bytes fit the fingerprint in its name, and it can be drawn. An old logo is no false
  statement, and saving the ad again repairs it, so it does not stop an approval. A hidden logo is the seller's choice and is not checked.
- **Bangla claims** are in `app/domain/grounding.py` next to the English ones and count for AI texts and for every ad. A test keeps them equal to the playbook's `banned_claims`.
- "Treat" as food or in "treat yourself" is no health claim. Every other use still is.
- The claims rule is not split: numbers, contacts and claims already have a `code` each, and all of them block.
- `RULESET_VERSION` becomes 6.

## Alternatives
- Compare with the exact discount: people round, and 33.33% has no exact way to be said.
- Block an old logo: a new logo would take the approval from every older ad.
- Advise against soft words without a fact ("fresh", "pure"): nearly every food ad would get the advice, and people stop reading it.

## Consequences
- An approved ad whose offer ended loses its approval when it is checked again. The way out is a later last day in the brief, or an ad without the offer.
- Rules that do not apply to an ad give no result, so the number of results differs between ads.
