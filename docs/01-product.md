# Product

What AdBanao is, who it is for, what it does today, what it promises and what it does not.
Sources merged here are listed in the [docs index](README.md#where-the-old-documents-went).

## The idea

A small seller in Bangladesh enters one product (name, price, offer, key features, a photo) and a brand
(name, colours, logo). AdBanao turns those facts into a social-media ad, in English or Bangla: an image ad plus the
words that go with it (headline, tagline, button text and post text). The AI may write words and paint backgrounds;
it never alters the product photo or the price. Every ad is an editable scene, every edit is checked again, and a
person approves the ad before it can be downloaded. Everything runs on free tiers.

## Users

| Person | Needs | What matters |
| --- | --- | --- |
| Small shop owner (main user) | A good-looking ad in minutes, no design skill, Bangla and English | Guided form, plain words, works on a phone |
| Freelancer or small agency | Several brands, consistent look, proof for the client | Brands kept apart, checks with reasons, download |
| Reviewer or approver | Confidence before publishing | Clear results with reasons; nothing exported without approval |
| Admin (the team) | Keep the service healthy and safe | Admin console: users, suspension, activity log |

## What it does today

| Area | State |
| --- | --- |
| Accounts | Sign up with email and password, email verification by code, profile with photo, change password |
| Brands and products | Create, edit, archive and restore; logo and product photo upload with content checks |
| Ad words | Written by Gemini, Groq, OpenRouter or Cloudflare from the entered facts only, checked by the fact checker; labelled basic text when no AI is available |
| Ad image | Server-rendered in four sizes (Facebook post, Instagram square, story, banner) and five colour templates; the user can move and resize the parts |
| AI background | Optional painted backdrop (Cloudflare FLUX), off until its key is set, limited per person per day |
| Checks | Price, claims, brand, photo integrity and readability, each with a reason. When asked, the browser also reads the words back out of the picture (advice) |
| Approval and download | A person approves; download is refused unless the approval matches the current content |
| Safety | Rude-word filter on names, descriptions and ad text; uploaded photos checked by a vision model (Cloudflare or Gemini) when a key is set |
| Admin | Separate sign-in with a secret word, user list, suspend, roles, activity log, CSV export |

What is planned, in order, is the task ledger (`docs/agent/TASKS.md`, kept with the agent files). The old 37-goal
roadmap is in the [archive](archive/07-roadmap.md).

## The promises (invariants)

These hold in every version. Changing one needs an [ADR](adr/README.md) and the owner's approval.

1. The product photo bytes and the price are never generated or changed by AI.
2. Approval belongs to one exact version of an ad; any edit needs a new approval.
3. Every check result is `verified`, `issue_found` or `cannot_verify`; an empty run is never `verified`.
4. Numbers, prices and claims in AI text must come from the user's facts (grounding).
5. Every AI step has a non-AI fallback; the app works with no AI keys set.
6. Each person sees only their own data.
7. Free tiers only: no paid API and no service that needs a card.
8. No secrets in git, logs, prompts to AI providers or chat.

## Requirements

Functional requirements, condensed from the original list (FR-01 to FR-19, in the [archive](archive/02-features-and-requirements.md)):

| Area | Requirement |
| --- | --- |
| Accounts | Create an account, verify the email, sign in and out; see only your own data |
| Facts | Create and edit brands and products; prices and units in common formats are normalised, ambiguous input is refused with a clear message; missing facts are shown before generation |
| Words | Description, headline, tagline and button in English or Bangla from the entered facts only; invented numbers, currencies, contacts or unsupported claims are rejected |
| Image | Render from a template in several sizes with the original photo untouched; edit text, layout, template, size and background |
| Checks | Every check returns one of the three results with a reason and severity, and runs again after every edit |
| Approval | Only a person approves; only an approved, unchanged ad can be downloaded |
| Interface | Works on a phone, in English and Bangla |

Quality requirements:

| Quality | Requirement |
| --- | --- |
| Correctness | No `verified` without evidence; no evidence means `cannot_verify` |
| Integrity | The uploaded photo is stored byte for byte and never altered |
| Reliability | When an AI service fails or is rate limited, the user still gets a usable result and a clear message |
| Security | OWASP Top 10 reviewed, uploads checked by content, secrets never in the repository |
| Privacy | People are told that free AI providers may use what they submit |
| Accessibility | Keyboard usable, WCAG AA contrast, results never shown by colour alone |
| Languages | English and Bangla text, Bangla digits accepted, Bangla fonts bundled |
| Cost | Runs on free tiers for development, demo and launch |

## Limits and honest claims

| Safe to claim | Do not claim |
| --- | --- |
| Makes the ad words and the image from one set of facts | That it guarantees accuracy or catches every false claim |
| Catches wrong prices and unsupported claims against the entered facts | That generated text is guaranteed correct (it is checked, not guaranteed) |
| Never changes the product photo, and can prove it (SHA-256) | That it predicts sales or ad performance |
| Checks the ad again after every edit and explains every issue | That it replaces human approval |

Known limits: AI checks cannot be 100% accurate; free AI writing is weaker in Bangla; creative quality is subjective;
the editor covers basic edits, not full design; free hosting sleeps when idle (the first visit takes about a minute).

The evaluation plan (30 to 50 test ads with injected errors, reporting catches, misses, false alarms and the
`cannot_verify` rate) and the corner-case list are in the archive: [limitations and evaluation](archive/14-limitations-and-evaluation.md),
[corner cases](archive/13-corner-cases.md).

## Risks

| Risk | Mitigation |
| --- | --- |
| Free AI services change limits, models or terms | Provider interface, model names as settings, fallback chain, basic text |
| Bangla quality in free AI writing | Label results honestly, bundle Bangla fonts, review sample ads by hand |
| Pillow shapes Bangla wrongly without the Raqm layout engine | Raqm check in `/health/ready`, golden images and reading the words back (P5-03) |
| Free hosting sleeps, first request is slow | Waking-up message, health ping |
| People read "verified" as a guarantee | Wording "no issues detected", approval always by a person |
| Uploaded images the user does not own | Planned: ownership confirmation, terms, restricted-product warning |

## Competitors

AdBanao competes on checking the facts and a simple one-form flow, not on design tools. Canva is design-first;
AdCreative.ai sells creative scores that cannot predict sales; Creatify's AI video can drift from the real product;
Adobe GenStudio is complete but built for enterprises. This comparison has not been re-checked against their current
features.

## Faculty suggestions

Suggestions from earlier faculty reviews and how they were applied: [archive/FACULTY_SUGGESTIONS.md](archive/FACULTY_SUGGESTIONS.md).
New suggestions become rows in the task ledger.
