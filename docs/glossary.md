# Glossary

Domain words used in the code, the API and these documents. Code names follow this list (CLAUDE.md: no
abbreviations except id, url, api, ai, db).

## Product and ads

| Term | Meaning |
| --- | --- |
| Seller | The person who makes ads for their own products (the main user) |
| Brand | A seller's brand: name, logo, colours and profile. Owned by one user |
| Product | One product of a brand, with its facts and its original photo |
| Facts | What the seller entered about a product: name, price, original price, unit, key features, specs, allowed claims. The only source AI text may use |
| Original photo | The uploaded product photo, kept byte for byte and identified by its SHA-256. Never changed by AI |
| Ad | One advertisement for one product: words, a scene, a rendered image, a status |
| Ad words | Headline, tagline, button (call to action) and description; plus the post text built from the facts |
| Scene | The editable description of an ad (words, size, template, layout, background, photo reference) that the renderer draws |
| Render | The PNG the server draws from a scene. The server render is the final, checked image |
| Template | A named colour set for an ad: `forest`, `cream`, `sunrise`, `midnight`, `sage` |
| Size | An ad format: `fb` (Facebook post), `ig` (Instagram square), `story`, `banner` |
| Layout | Where each part of the ad sits, as percentages of the canvas; the seller can move and resize parts |
| Background | What is behind the ad: template colour, a built-in picture or an AI background |
| AI background | An optional decorative backdrop painted by an image model, with no text, products or people |
| Basic text | Ad words made by plain template code when no AI reply passes the checks; labelled `basic` |
| Archive | Hide a brand or product without deleting it, so ads that use it keep working |

## Checking and approval

| Term | Meaning |
| --- | --- |
| Grounded | Generated only from the facts, and checked against them |
| Fact checker | Code that finds numbers, currencies, contacts and claims in AI text that the seller never entered |
| Rule | One thing an ad is checked for (`price_matches`, ...); the table `check_rules` says how serious a problem is and whether it stops the approval |
| Repair, fix | Changing an ad so that a rule no longer finds a problem. It makes a new version that still needs approval |
| Check | One verification of one aspect of an ad (`price`, `claims`, `brand`, `integrity`, `quality` for readability, `ocr` for words read back, `opinion` for what an AI thinks) |
| Result | The outcome of a check: `verified`, `issue_found` or `cannot_verify` ("not enough evidence"). An empty run is never `verified` |
| Severity | How serious an issue is: `critical`, `warning`, `suggestion` |
| Words (of a sentence) | The code and values the API sends beside an English sentence, so that a page can say it in Bangla |
| Check run | One run of all checks on one ad version; each finding names the check rule it comes from |
| Check rule | One thing an ad is checked for, with a code such as `price_matches` |
| Content hash | SHA-256 of a version's scene and render |
| Approval | A person's decision that one ad version may be published. The next edit makes a version without one |
| Ad status | `draft`, `needs_fix`, `verified`, `approved`; follows from the current version's approval and latest check run |
| Ad version | An immutable snapshot of an ad: scene, picture, post texts. Every edit adds one; an approval belongs to one |
| Playbook | The versioned file of marketing and design options that ads are planned from |
| Audience | A seller's own group of buyers: age, gender focus, place, language, reading level, spending, interests |
| Segment | One of the playbook's ready-made groups of buyers |
| Brief | What an ad for a product should do (goal) and for whom (a segment or an audience), with offer, occasion, language and format |
| Draft of a brief | The brief form filled in from the seller's own words; it is not stored |
| Suggested ad (variant) | One of three ads drawn for a brief; it becomes an ad when the seller picks it and is deleted after a day otherwise |
| Cutout | The product photo without its background; the original photo always stays next to it |
| Segment | A group of buyers in the playbook, such as family shoppers. It steers look and tone |
| Goal | What an ad has to achieve, such as "sell now" or "get messages" |
| Archetype | A tested arrangement of an ad's pieces, with a layout for every size |
| Slot | The place of one piece in a layout: photo, logo, badge, headline, tagline, price, button, contact |
| Look | An overall style with its own colours and font pairs, such as "clean and minimal" |
| Occasion | A festival or season with its colours, such as Eid |
| Background library | Ready backgrounds for the ads of everybody: three that came with the app, and those the server paints at night |
| Theme | What some pictures of the background library have in common: a look for any day, or an occasion |
| Brand profile | What a brand stands for (vision), its traits, style, font pair, words to use and to avoid, and its contact |
| Trait | One of eight words for a brand's character, such as "premium"; a brand has up to three |
| Swatch | One colour a palette is made from, as #rrggbb. A brand's swatches are its first five colours |
| Palette | The colours of an ad by role: background, surface, text, accent and on-accent (words on the accent) |
| Type pair | The fonts of the headline and of the other text, in Latin and Bangla letters |

## People and access

| Term | Meaning |
| --- | --- |
| User | An account. Role `user` or `admin` |
| Admin | A user with the admin role who signed in on the admin page with a secret word |
| Secret word | A second password only admins have, set on the server |
| Session | One sign-in, held in the `adbanao_session` cookie |
| Activity event | A logged action: who did what to whom, when |
| Workspace | The tenant that owns brands, products and ads; every query on them is scoped by `workspace_id`. Everybody has their own |
| Member | A person in a workspace, as `owner` or `editor` (may change its content) or `viewer` (may only look) |

## Engineering

| Term | Meaning |
| --- | --- |
| Provider | An adapter to an outside service (LLM, vision, image, mail, storage) behind an interface |
| Fallback | The non-AI path every AI step has, so the app works with no keys |
| Job | Long work, such as an AI call, run by a worker from a Postgres queue |
| Invariant | A promise that holds in every version (see [01-product.md](01-product.md#the-promises-invariants)) |
| ADR | Architecture decision record: a short note on why a choice was made ([adr/](adr/README.md)) |
| Task | One row of the task ledger, id `P<phase>-<nn>` |
| Catalogue case | A test case written by the team with an id such as `UT-NORM-004` |
| Migration | A versioned change to the database structure (Alembic) |
| CI | Continuous integration: the checks GitHub Actions runs on every pull request |
| OCR | Reading text from an image; here the browser reads the words of a finished ad back (P6-05) |
| Raqm | The text layout engine Pillow needs to shape Bangla correctly |
| venv | A Python virtual environment for this project's packages |
