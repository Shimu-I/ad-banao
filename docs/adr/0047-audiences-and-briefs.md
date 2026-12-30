# ADR 0047: A brief names its product and one kind of buyers, and free words only fill in its form

Status: proposed (2026-12-30, agent, task P5-07). Becomes accepted when the owner merges the pull request.

## Context
The planner (P5-10) needs to know what an ad should do and for whom. Sellers should not have to fill in a long form for that, and some would rather write one
sentence. What an AI reads from that sentence can be wrong, and it must never invent a price or an offer (invariants 1 and 4).

## Decision
- Tables `audiences` and `briefs` (0055). A brief names a product and exactly one of a group of the playbook (`segment`) or an own audience (`audience_id`); the
  database checks it. The brand comes with the product and is not stored again.
- The price stays in the product, its one place. The form shows it, and saves a changed one in the product first. A brief needs a product with a photo and a price.
- Three answers are enough: product, price, goal. Buyers, language and format get a default when the brief is made and are stored, so a later playbook does
  not change old briefs. The goal "offer" needs an old price or the words of the offer; the group "festive_shoppers" needs an occasion.
- `POST /briefs/draft` fills in the form from free words and stores nothing. It asks the AI router once (task `BRIEF`); without an AI, plain rules read the text.
- **Choices** (goal, group, occasion, language, format) may be understood from the words. **Facts** (prices, the words of the offer) count only when they are in the
  text, whoever read it. A price is not taken when the text names another currency. The last day of an offer is never guessed.
- Phone numbers, email addresses and links are replaced before the text goes to a provider. Products and own audiences are found by name on the server, so
  their lists never leave it.
- `inferred_fields` names every field that was filled in. The page shows each as a chip that leads to its box; the chip goes when the person changes the
  value. At most two questions are asked, the most important ones first.

## Alternatives
- The price in the brief: two places for one fact, and the checks would have to say which is right.
- Copying a group of the playbook into an audience for each brief: many equal audiences that nobody made.
- A chat that asks until everything is known: slower than a form, and more calls to a free provider.
- Storing the free words: nothing needs them later, and people may write private things.

## Consequences
- Goal, group and occasion are enums of the API. A test compares them with the playbook; the database does not list them, because the lists may grow.
- No ad follows a brief yet; P5-10 plans from it and P5-15 leads through the form.
- The rules find less than an AI does. What they miss is left empty and asked for.
