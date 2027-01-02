# ADR 0065: An AI gives its opinion on a finished ad when the seller asks

Status: proposed (2027-01-02, agent, task P6-12). Becomes accepted when the owner merges the pull request.

## Context
The rules of tier 1 and 2 measure. None of them can say whether an ad suits its buyers, or whether the eye finds the product. An AI that looks at pictures can have an opinion on that, but it can be
wrong, its free calls are few, and the same calls check uploaded photos.

## Decision
- **Four questions**, each 1 to 5 with a short reason in English and Bangla: tone, focal point, clutter, buyers (`app/ai/critic.py`). The brief of the ad, its buyers and its brand are the yardstick. An ad
  without a brief is not asked about its buyers, and about its tone only when the brand has one.
- **Advice only.** The rule `ai_opinion` (tier 3, part `opinion`, migration 0070, `RULESET_VERSION` 9) does not block. 1 and 2 are advice, 3 and more pass. It changes neither the result of a check nor an approval.
- **Only when asked.** A button on the ad's page; `POST /ads/{id}/versions/{version_no}/opinion`, also as a job (`ad.opinion`). The hint under the button says that a copy of the picture leaves the site;
  the privacy page says so too.
- **Once per version.** The picture of a version never changes, so a second request gives the first answer. A new check keeps it, an edit drops it.
- **Task `critique` of the router,** with the services of the photo check (`AI_VISION_CHAIN`). It leaves 20 calls a day of each service for the other tasks (`reserves`).
- **No answer, no finding.** Without a key, with the free calls used up or after an unusable answer the request is refused with 503 and nothing is saved. Nothing says "verified" that nobody looked at.
- **The AI's words are treated as foreign text:** at most 200 characters, no control characters, nothing when a rude word is in them. It is told to suggest no price, number or claim.

## Alternatives
- After every check: each edit would use a free call, and each ad would leave the site without a question.
- One finding with an average: the seller would not know what to change.
- A daily number per person: the limit for AI routes, once per version and the reserve are enough; it would need one more setting.
- `cannot_verify` when nobody answered: a lasting line on the scorecard for something the seller can simply ask again.

## Consequences
- Scores are no measurement: the same picture may get another score from another service.
- The notes are written by an AI and nobody checks them for truth. The page calls them an AI's opinion.
- The picture shows what the ad shows, so a WhatsApp number on the ad is sent too. In the words of the brief contacts are hidden.
