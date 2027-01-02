# ADR 0059: A repair is tried on a copy and kept only when fewer problems are left

Status: proposed (2027-01-01, agent, task P6-04). Becomes accepted when the owner merges the pull request.

## Context
The checks say what is wrong, and many of these problems have one obvious answer: the product's price of today, the real discount, a colour that can be read. A fix can also
break something else: a moved text lands on other words, a shorter headline makes a new claim.

## Decision
- **A rule may have `fix(ctx)`.** It returns the fields of the scene to change and saves nothing. `app/verification/repair.py` tries each fix on a copy, draws and checks it
  again, and keeps it only when fewer problems are left; problems that block count first. There are at most two rounds.
- **`POST /ads/{id}/fix`** repairs all problems or those of the named rules. The result is a new version with its own check, **never an approval** (invariant 2). When nothing
  helps, no version is made, so a second call changes nothing.
- **What decides the new value:** price, unit, brand, contact and logo come from the product and the brand; the discount is worked out from the two prices, the other words stay;
  words with an unsupported claim give way to new ones from an AI, or from the basic template without one. AI words pass the fact check first, and no AI touches the price (invariant 1).
- **An added text with a problem is hidden, not deleted,** because nobody can write it again for the seller.
- **Colours and places:** black or white words where that is enough, else the soft patch; words that cover the product or leave the safe zone go to the nearest free place.
- **Who repaired it** is in `fixed_by` of the finding, in the check of the version that had the problem (migration 0065): `rules`, or the name of the AI.
- **A new photo of the product** takes the place of the old one in the ad, without its background when the ad showed it so and that picture exists (added 2027-01-02). The photo is the seller's own file,
  unchanged (invariant 1). Before, this was left to the seller, but an ad with the old photo cannot be approved anyway, and the old version stays in the history.
- **A finished picture that is gone or shows another product** is drawn again from the same scene (added 2027-01-02). The new drawing is kept only when the check of the product passes.
- Not repaired: an offer that is over (only the seller knows whether it goes on), a damaged or missing photo, and wrong prices of the product itself.

## Alternatives
- Repair while checking: an ad would change without being asked, and a check must only look.
- Judge a round as a whole: one harmful fix would throw the good ones away.
- Always take out the claim and keep the rest of the sentence: "Guaranteed to last" becomes "to last".

## Consequences
- Each tried fix draws the ad once, so a repair of an ad with many problems takes some seconds. It is one request; the texts of an AI are asked for once.
- The route counts as an AI route: it needs a verified email address and shares the limit per person.
- A moved button can stand above the price. The seller sees it before approving.
