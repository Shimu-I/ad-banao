# ADR 0049: One AI call plans an ad, code checks it and decides the rest

Status: proposed (2026-12-31, agent, task P5-10). Becomes accepted when the owner merges the pull request.

## Context
Until now an AI wrote four texts for a product and the seller chose everything else. Brand, buyers, goal and festival were stored, but no ad followed them.
P5-15 will show three ads for a brief to pick from. The free services answer slowly and allow few calls, so a chain of agents is not possible.

## Decision
- One call of the router (task `PLAN`) returns three variants: layout, palette, font pair, button, texts in English and Bangla, background and reasons. It may only
  choose from the part of the playbook that fits the brief. What the brand has decided itself, such as its colours, is not a choice.
- Code checks the reply: choices from the list, three different layouts, facts, claims, lengths and forbidden words. The service is told once what was wrong, then
  the next service is asked, then plain rules plan the ad. The router got a `check` for this, so a refused reply counts like one of the wrong shape.
- Code decides what must not be guessed: the five colours (ADR 0045), the discount on the badge, the button's text and the phrases a brand always uses.
- A bad reason or background text is replaced by a default and does not refuse the plan. Neither says anything about the product.
- The plan is a row of `design_specs` (0057) with the version of the playbook. It is never changed; a new plan adds a row. Ad versions can link to it.
- No transaction is open while the AI is asked. The brief is looked up again before the plan is stored.

## Alternatives
- Several agents (strategy, texts, design): three to five times the calls and the time, and each can contradict the others.
- Letting the AI give colours or places: contrast and overlaps would need repairs that tested layouts do not need.
- Only the brief's language: a third fewer words, but the other language would need a second call when the seller switches.
- Tables for variants and texts: nothing asks for one of them alone.

## Consequences
- The offer's words and its last day are facts now, so an ad may repeat them. The seller's notes are wishes: a number that is only there is refused.
- A brief for an own audience uses the looks and the writing style of the nearest group of the playbook.
- Not used by any page yet: P5-11 draws the layouts, P5-13 finds the background, P5-15 shows the variants.
- Old plans are kept until P5-15 decides how long an unused one stays.
