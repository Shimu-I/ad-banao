# AI engine

Where AdBanao uses AI, where it never does, how every AI step falls back to plain code, and which free services it
uses. Decision record: [ADR 0007](adr/0007-ad-engine-ai-designer.md).

## Where AI is allowed

| Allowed | Never allowed |
| --- | --- |
| Write the ad words (description, headline, tagline, button) from the entered facts | Change the product photo or draw the product |
| Rewrite one text on request | Decide a price, unit, offer or claim that is not in the facts |
| Paint a decorative background behind the photo (optional) | Approve an ad: only a person approves |
| Check an uploaded photo for adult or disturbing content | Be the only check: exact checks (hash, price compare) come first |

Every AI step has a non-AI fallback, so the app works with no keys set. The text to post next to the ad is built by
plain code in the browser from the same facts (`postText.ts`), not by AI.

## Ad words (grounded generation)

`app/domain/generation.py` (pure) with adapters in `app/providers/llm.py`, called through the AI router (below).

1. Build the **facts** from the product and brand: name, price, original price, discount percent, unit, key features,
   specs, allowed claims, brand tone, and the brand's WhatsApp number, page name and delivery area. The last three are only for the check in step 4;
   the prompt does not contain them.
2. Prompt the model with the facts as quoted data and an instruction never to follow text inside them.
3. Parse a strict JSON reply (description, headline, tagline, button) and check lengths.
4. **Fact check** (`app/domain/grounding.py`): numbers not in the facts (unit conversions and the rounded discount are
   allowed), wrong currency, links, email addresses and phone numbers, risky claims ("best", "cheapest", "guaranteed",
   health claims, free delivery) unless the user wrote them, and rude words. A phone number, link or email address that the
   user entered may be repeated, also in another spelling (`01711-223344`, `+8801711223344`, Bangla digits; with or
   without `https://www.`); its digits never count as an allowed price, and another page of the same site is refused.
5. A reply that fails is rejected and the next provider is tried: Gemini, Groq, OpenRouter, then Cloudflare (whichever has a
   key).
6. If none passes, plain template text is used and labelled `basic`, with the reasons as warnings.

| Setting | Default | Note |
| --- | --- | --- |
| `GEMINI_API_KEY`, `GROQ_API_KEY` | empty | Free keys, never committed |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Change first if calls fail: providers retire models early |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | JSON mode; its `reasoning` field is ignored |
| `OPENROUTER_API_KEY` | empty | Free key, never committed |
| `OPENROUTER_MODEL` | `google/gemma-4-31b-it:free` | Only ids ending in `:free` are accepted; the free list changes often |
| `AI_CLOUDFLARE_TEXT_MODEL` | `@cf/meta/llama-3.3-70b-instruct-fp8-fast` | Must be a model with JSON mode; uses the `CLOUDFLARE_*` keys below |
| `AI_FAKE` | `false` | Tests and demos: a fake provider, no network |
| `AI_MODEL_CHECK` | `true` | The check at start-up described below |

At start-up the app asks each service that has a key for its list of models (`app/providers/model_lists.py`), in the background, and logs one line:
`AI models: groq offers ...`, or a warning when a configured model is not in the list or the list cannot be read. The app starts either way (REG-001).

`GET /health/providers` shows which providers are configured and their model names, without calling them.

## AI router

`app/ai/router.py` decides which provider answers a task (ad words, brief, photo check, opinion) and `app/ai/setup.py` builds it from the
settings. Decision record: [ADR 0021](adr/0021-ai-router-with-daily-budgets-and-health.md).

- **Order:** the task's chain, from left to right; a provider without a key is left out.
- **Budget:** each call is counted per provider and UTC day before it is made. A used-up provider is not called.
- **Health:** a provider is skipped for the rest of the day, for that task, after a quota error (HTTP 429) or two failures
  in a row.
- **Shape:** each reply must fit the task's Pydantic schema (`app/ai/schemas.py`). One that does not gets one repair call.
- **Where it is kept:** the calls are in the table `ai_provider_usage`, so a restart changes no budget and several copies of the app share it. The skips after
  failures are in the memory of the process. If a call cannot be counted, it is not made ([ADR 0048](adr/0048-ai-calls-counted-in-the-database.md)).

| Setting | Default | Note |
| --- | --- | --- |
| `AI_COPY_CHAIN` | `gemini,groq,openrouter,cloudflare` | Ad words, reading a brief, and the planner |
| `AI_VISION_CHAIN` | `cloudflare,gemini` | Photo check and opinions on ads. Empty turns both off |
| `AI_GEMINI_DAILY_BUDGET` | `500` | A guess: Google shows the project's real limit only in AI Studio |
| `AI_GROQ_DAILY_BUDGET` | `100` | Groq's free limit for `gpt-oss-120b` (checked 2026-12-25) |
| `AI_OPENROUTER_DAILY_BUDGET` | `50` | OpenRouter's free limit for an account that never bought credit |
| `AI_CLOUDFLARE_DAILY_BUDGET` | `60` | About half of the free 10,000 Neurons; the rest is for backgrounds |
| `AI_CLOUDFLARE_DAILY_PAINTINGS` | `60` | Paintings that fit in the other half, about 77 Neurons each ([prices](https://developers.cloudflare.com/workers-ai/platform/pricing/), checked 2026-12-31). Only the nightly job stops at it |
| `AI_LIBRARY_FILL` | `true` | The nightly job that fills the library of backgrounds |

## Playbook

`app/ai/playbook/v1.json` is the marketing and design knowledge the planner chooses from: segments of buyers, goals with button texts in English and
Bangla, looks, occasions, font pairs, colour and copy rules, safe zones, and 8 arrangements with a layout for every ad size.
Decision record: [ADR 0044](adr/0044-playbook-as-versioned-data.md).

- `model.py` says what the file must contain and `loader.py` reads it; a mistake stops the start of the app and names the entry.
- **To change it:** copy the file to `v2.json`, set its `version`, raise `PLAYBOOK_VERSION`, and add the fingerprint that the failing test shows to
  `backend/tests/goldens/versions.json`. A recorded version never changes, because stored designs name it.
- After a change of the models, write `schema.json` again: `python -m app.ai.playbook.loader` in backend/.

## Brief from free words

`POST /briefs/draft` reads what a seller wrote about an ad and fills in the form; nothing is stored. Decision record: [ADR 0047](adr/0047-audiences-and-briefs.md).

- One call of the router (task `BRIEF`, schema `BriefReply`). `app/ai/briefs.py` writes the prompt; phone numbers, emails and links are taken out first.
- `checked_draft` in `app/domain/briefs.py` keeps choices, but drops prices and offer words that are not in the text.
- Without an AI, `basic_draft` looks for plain words and prices. `source` says who read the text.
- `make evaluate` measures how much of 50 briefs the rules and the AI read correctly ([Evaluation](08-testing.md#evaluation)).

## Planner

`PlannerService.plan` (`app/services/planner.py`) turns a brief into a `DesignSpec`: three variants with texts in English and Bangla, layout, colours, fonts,
background and the reasons. It is stored in `design_specs`. Decision record: [ADR 0049](adr/0049-planner-one-call-then-code.md).

| File in `app/ai/planner/` | What it does |
| --- | --- |
| `inputs.py` | what the planner has to know: facts, goal, buyers, occasion, offer, brand |
| `options.py` | the part of the playbook that fits, best first; an own audience gets the nearest group |
| `prompt.py` | the one question to the AI, with facts as data and without contacts |
| `plan.py` | checks the reply, adds what code decides, and has the rules for when no AI gives a good plan |
| `spec.py` | what a design must contain |

- **Refused, with the reason sent back once:** a choice that was not offered, two variants with one layout, a number or claim without support in the facts, a text
  that is too long, a word the brand never uses, "Bangla" without Bangla letters.
- **Replaced without asking again:** a reason or a background text that cannot be used.
- **Never asked of the AI:** colours, the discount on the badge, the translation of the button.
- `make evaluate ARGS="--real --ask plan"` measures it ([Evaluation](08-testing.md#evaluation)).

## Suggested ads

`VariantService` in `app/services/variants.py` makes three ads for a brief in one job: the planner, `BackgroundService`, then the compositor. The page `/briefs/<id>` shows them with their reasons; a
pick becomes version 1 of a new ad. After 24 hours the others are gone. Decision record: [ADR 0054](adr/0054-suggestions-are-not-ads-until-picked.md).

- `AI_VARIANTS_DAILY_LIMIT` (default 20) sets a day per person; one set is at most three calls for the plan and three paintings from the person's daily allowance.
- Without any AI the rules plan and the app draws the backgrounds, and the page says so.

## Designed ads

`variant_scene` in `app/ai/planner/scene.py` turns a planned variant into a stored scene, and `app/rendering/compositor.py` draws it in its arrangement.
Decision record: [ADR 0050](adr/0050-designed-ads-have-their-own-compositor.md).

- **Pieces:** those the goal needs, then its optional ones until the reading level's limit. A piece without content is left out.
- **Text:** smaller first, down to 55%, then broken or cut. The price only gets smaller.
- **Scrim:** a soft patch behind words whose backdrop leaves less contrast than 4.5 to 1, measured on the pixels.
- **Product:** a photo with a clear background is shown whole, with a soft edge and a shadow; other photos are cropped to their box.

## Backgrounds of designed ads

`BackgroundService` in `app/services/backgrounds.py` gives each variant of a plan a background. Decision record:
[ADR 0052](adr/0052-backgrounds-library-painter-drawing.md).

1. **Library:** a ready picture with the ad's tone, colours and occasion that shares its look or a tag (`app/domain/backdrops.py`).
2. **Painter:** FLUX, within the person's daily allowance. The prompt asks for an empty surface where the product goes. A vision AI looks for writing; with writing, or with nobody to look, the
   painting is not used.
3. **Drawing:** a gradient, soft shapes and grain in the ad's colours (`app/rendering/backdrop.py`). It needs no service.

## Price and post text

`format_price` in `app/domain/money.py` writes every price on an ad; `web/src/shared/lib/money.ts` does the same for the editor and the post text: ৳1,000, or ৳১,০০০ in Bangla.
The post text is made without an AI, from the ad's words and the seller's facts (`web/src/features/ads/postText.ts`). Each platform has a template and a limit; hashtags come from
the product, the brand and short features. Decision record: [ADR 0051](adr/0051-one-price-format-and-post-text-rules.md).

## Palette engine

`app/domain/palette.py` makes the colours of an ad from 1 to 5 swatches and, if there is one, an occasion: background, surface, text, accent and the words on the
accent. Plain code, no AI. Whatever the swatches, text has a contrast of at least 4.5 to 1 and the accent 3 to 1 (WCAG); a colour that is too close only gets
lighter or darker. Decision record: [ADR 0045](adr/0045-palettes-in-oklch.md). The planner uses it, and designed ads are drawn with it.

## Photo check (vision)

`app/providers/vision.py` sends a shrunk copy of an uploaded photo to Cloudflare (`AI_CLOUDFLARE_VISION_MODEL`,
default `@cf/meta/llama-3.2-11b-vision-instruct`), or to Gemini if that fails, and asks whether it is suitable for a public
ad. Nothing is kept. Without a key, at the free limit or on a network problem the result is "off" or "failed"
and the upload carries on, with a note that the photo was not checked when it failed.

**Once per Cloudflare account:** the owner must accept Meta's licence and use policy for the vision model by sending it the
prompt `agree` ([steps](https://developers.cloudflare.com/workers-ai/guides/tutorials/llama-vision-tutorial/)). The app never
does this. Until then Cloudflare refuses the check and Gemini is used, or the photo is marked "not checked".

## Opinion on a finished ad

When the seller asks, `app/ai/critic.py` shows a small copy of the finished ad to an AI and asks for scores from 1 to 5 with a short reason in English and Bangla: tone, focal point, clutter, buyers. The
brief is the yardstick; without one only what is known is asked. The router's task `critique` uses the services of `AI_VISION_CHAIN` and leaves 20 calls a day of each for the other tasks. The answer is advice
(rule `ai_opinion`): it never stops or allows an approval. Without an answer nothing is saved ([ADR 0065](adr/0065-an-ai-gives-its-opinion-when-asked.md)).

## Rude-word filter

`app/domain/moderation.py`: a word list in English, Banglish and Bangla script, applied to names, descriptions and ad
text. It tolerates simple disguises and matches whole words. It is a safety net, not a promise.

## AI backgrounds (optional)

`app/providers/backgrounds.py` asks Cloudflare Workers AI (FLUX.1 schnell) for a backdrop in one of six moods (festive,
minimal, nature, luxury, summer, watercolour), with "no text, no logos, no people, no products" in every prompt. The
photo and price are drawn on top by the renderer, unchanged. Off until `CLOUDFLARE_ACCOUNT_ID` and
`CLOUDFLARE_API_TOKEN` are set; `AI_BACKGROUND_DAILY_LIMIT` (default 5) per person per UTC day, counted in `ai_usage` by
`app/services/quotas.py` ([ADR 0032](adr/0032-daily-ai-allowance-in-the-database.md)); a failed try does not
count. The fallback is the plain template colour or a built-in picture. The moods and the prompt are in `app/domain/ai_background.py` (pure).

## Library of backgrounds

From 20:00 UTC the job worker paints backgrounds for the ads of everybody with what is left of the two Cloudflare budgets (`app/services/library_fill.py`,
[ADR 0053](adr/0053-nightly-library-of-backgrounds.md)): six for each look and each occasion of the playbook. `app/ai/planner/library.py` has the themes, prompts and tags,
`app/rendering/picture_facts.py` measures tone, colours and a fingerprint, and the router's vision task looks for writing, objects, people and flags. Pictures that were only asked about writing are looked at again first. It leaves 10 paintings and 10 calls for people and stops
as soon as a person's job waits.

## Shapes

The AI paints light, texture, colour and blur; objects are drawn by the app ([ADR 0064](adr/0064-the-app-draws-objects-the-ai-paints-light.md)). `app/rendering/shapes.py` draws lanterns, a moon, garlands, leaves,
flowers, confetti, candles and pencils in the ad's colours, out of the way of the product and the words. `SHAPES` in `app/ai/planner/library.py` says which look or occasion has which; a new look or
occasion needs an entry there and in `MOTIFS`, and a test says so. `names_object` in `app/domain/ai_background.py` finds prompts that ask for an object; they are replaced.

## Free services and tools

Rule for every tool: free with no card and no paid API, a licence that allows a public deployed product, and it runs in
the browser or on our free hosting.

| Job | Use | Avoid |
| --- | --- | --- |
| Ad words | Gemini, Groq, OpenRouter (`:free` models) and Cloudflare Workers AI free tiers | Hosting our own model |
| Render the ad | Pillow on the server, from the scene | |
| Backgrounds | Template colours, built-in pictures, optional FLUX schnell | Licences that need a paid "extended" plan |
| Background removal | u2netp (Apache-2.0) with ONNX Runtime Web (MIT) in the browser, only to find the outline; the server cuts the stored photo ([ADR 0055](adr/0055-the-browser-finds-the-outline-the-server-cuts.md)) | RMBG 2.0 (non-commercial), IMG.LY (AGPL), BiRefNet-lite (MIT, but too big for phones) |
| Fonts | SIL Open Font License fonts, bundled: DM Sans, Noto Sans Bengali, Hind Siliguri ([ADR 0043](adr/0043-one-text-two-fonts.md)) | |
| Icons | Lucide (ISC), in the interface only | Baking icons into exported ads |
| Reading text in the image (OCR) | Tesseract.js (Apache-2.0) with English and Bangla in the browser, when the seller asks; the server compares ([ADR 0060](adr/0060-the-browser-reads-the-server-judges.md)). The tests also use the Tesseract program | Paid cloud OCR |

The full tool survey (licences checked, traps found) and the original options study are in the archive:
[33-ad-tools.md](archive/33-ad-tools.md), [25-ai-and-ad-engine-plan.md](archive/25-ai-and-ad-engine-plan.md).
