# Test cases that are not in the catalogue yet (P1-25)

The team approved every row proposed until 2026-12-29 (P8-15, point 1). The 119 rows whose tests were known are in docs/testing/ and their tests carry the IDs.
So are the nine rows for notifications and problem reports, approved later the same day. This file keeps the rest: new rows to approve (from P5-03), and approved
rows that P5-18 and P8-16 finish. A row leaves this file when it is in the catalogue.

## To approve: P5-03

The tests exist and carry UT-RND-005, UT-RND-001 or API-HEALTH-001 until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-RND-019 | Each script in its own font | P5 | split "Oil খাঁটি তেল, ৳285!"; draw the taka sign in 3 weights | Bangla and ৳ use the Bangla font, the rest DM Sans; ৳ is no empty box | P1 |
| UT-RND-020 | Bangla is not cut inside a letter | P5 | shorten "স্বাস্থ্যকর" to many widths | no cut before a vowel sign or after a joining sign | P1 |
| UT-RND-021 | The read-back notices broken letters | P5 | read text drawn without Raqm | less than 0.9 of the letters are read | P2 |
| API-HEALTH-003 | Not ready without text shaping | P5 | Raqm missing, in production and elsewhere | production: 503, `text_shaping` down, `/health` 200; elsewhere: 200, `missing` | P1 |

## To approve: P5-04

The tests are in backend/tests/unit/test_playbook.py, which is in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-PLAY-001 | Every version fits the schema | P5 | check each v*.json against schema.json; compare schema.json with the models | valid; identical | P1 |
| UT-PLAY-002 | References lead somewhere | P5 | break one reference or limit at a time (unknown archetype, look, goal, font, weight, missing size or slot, ...) | refused; the message names the mistake | P1 |
| UT-PLAY-003 | Content of version 1 | P5 | count the entries; look for archetypes per goal | 7 segments, 6 goals, 8 archetypes in 4 sizes, 6 type pairs; 3 or more archetypes for each goal | P1 |
| UT-PLAY-004 | Layouts are usable | P5 | compare the boxes of each of the 32 layouts | nothing overlaps; every text has room for a line; the photo has a quarter of the picture | P1 |
| UT-PLAY-005 | Button texts are honest and short | P5 | check them with no facts | no finding; 25 characters at most | P1 |
| UT-PLAY-006 | A version never changes | P5 | compare each file with its recorded fingerprint | identical; the highest is PLAYBOOK_VERSION | P1 |
| UT-PLAY-007 | No start with a broken playbook | P5 | start the app with one; ask for version 999 | the start fails; PlaybookError | P1 |

## To approve: P5-05

The tests are in backend/tests/unit/test_palette.py, which is in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-PAL-001 | Colour maths | P5 | contrast of black, grey and red on white; OKLCH of red, green and blue; there and back for any colour | 21, 4.48, 4.00; the published values; the same colour | P1 |
| UT-PAL-002 | Always readable | P5 | palettes from any 1-5 swatches, with and without an occasion (property-based); every look with every occasion | text and words on the accent 4.5 or more, accent 3.0 or more, on background and surface | P1 |
| UT-PAL-003 | Good colours stay | P5 | readable swatches; one strong colour; a yellow accent on white | unchanged; accent on a light tint; darker with the same hue, no more than needed | P1 |
| UT-PAL-004 | Occasion and brand | P5 | Eid with a red and a blue brand; any brand with gold | ground of Eid, different accents; hue within 15 degrees of the occasion | P1 |
| UT-PAL-005 | Wrong input | P5 | no swatches, 6, "#fff", "red"; a body contrast of 7 | ValueError | P2 |

## To approve: P5-06

The tests are in backend/tests/unit/test_brand_profile.py, backend/tests/api/test_api_brand_profile.py, backend/tests/integration/test_brand_profile_storage.py and
web/src/features/brands/profile.test.tsx, which are in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-BRAND-001 | WhatsApp number | P5 | 01711-223344 in nine spellings (Bangla digits, 880, 00880, brackets); +44 and 0091 numbers; numbers too short, too long or without a clear country | +8801711223344; the same number as E.164; refused with what to type | P1 |
| UT-BRAND-002 | Profile input cleaned and limited | P5 | padded texts, a trait and a phrase twice; vision 301, style 501, 4 traits, unknown trait or font pair, 21 phrases, phrase of 101, null lists | trimmed, merged, blank -> None; 422 for the rest | P1 |
| UT-BRAND-003 | Font pairs | P5 | compare the API's list with the playbook | identical | P1 |
| UT-BRAND-004 | Contacts of the brand are facts | P5 | AI text repeats the WhatsApp number, page and delivery area; another number; "Free delivery" that nobody entered | no finding; invented_contact; risky_claim | P1 |
| UT-BRAND-005 | Colours of a logo | P5 | flat logo, clear ground, all clear, 8 stripes, two reds, a gradient, grey, palette, 1-bit, 16-bit and CMYK files | most common first, exact values; clear ground left out; none; 5 at most; one red; 1 to 5; all readable | P1 |
| API-BRAND-006 | Save and change a profile | P5 | POST with every field, GET, list; POST name only; PATCH three fields | echoed, number as E.164; empty profile; only those fields change | P1 |
| API-BRAND-007 | Refused profile values | P5 | one phrase in both word lists, also over two requests; rude word in each text; rude word in words_never; whatsapp "12345" | 422; 422 inappropriate_text; 200; 422 that names the field | P1 |
| API-BRAND-008 | Palette | P5 | 3 main and 4 other colours, one of them twice | the first 5 different ones, main first | P1 |
| API-BRAND-009 | Colours from the logo | P5 | file before saving; saved logo; no logo; text file; 63 px; another person's brand | same colours, nothing stored; 404; 422 not_an_image; 422 too_small; 404 | P1 |
| IT-DB-012 | Rules of the profile in the database | P5 | store numbers that are not E.164; change each list; set the same list again | refused; updated_at rises; it stays | P1 |
| IT-DB-013 | Migration 0054 | P5 | upgrade with a brand, downgrade, upgrade; the same name in capitals after each step | brand kept, profile empty; the name is refused each time | P1 |
| IT-DB-014 | Profile in a backup | P5 | export and restore in another account; restore a damaged and an older backup | everything back; damaged parts left out, the rest kept | P1 |
| UT-WEB-047 | Profile in the brand form | P5 | fill in everything; change three parts; a fourth trait; number refused by the server; word in both lists; a box cleared after only the logo was refused; texts one longer than the API allows; axe | all sent; only the changed parts sent; not possible; the box is marked; not sent; the clearing is sent; refused; 0 axe violations | P1 |
| UT-WEB-048 | Colours in the brand form | P5 | take them from the saved logo, from a chosen file, from a clear one, when the server fails; five colours; no logo | they replace the old ones; a sentence says why not and the colours stay; no sixth; no button | P1 |

## To approve: P5-07

The tests are in backend/tests/unit/test_briefs.py, backend/tests/api/test_api_briefs.py, backend/tests/integration/test_brief_storage.py and
web/src/features/briefs (briefs.test.tsx, schemas.test.ts), which are in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-BRIEF-001 | Lists of the playbook | P5 | compare goals, segments and occasions of the API with the playbook | identical | P1 |
| UT-BRIEF-002 | Audience and brief input | P5 | name only; ages 12, 101 and mixed up; 11 interests; both kinds of buyers; an offer that ended yesterday; product in a change | defaults; refused | P1 |
| UT-BRIEF-003 | Rules read a text | P5 | English and Bangla sentences with goal, prices, offer, festival, format; words inside other words; two names that fit | only what is plainly said; nothing; the longest name | P1 |
| UT-BRIEF-004 | Facts of an AI reply | P5 | a price, old price or offer that is not in the text; dollars for a product in taka; festival group without a festival | dropped; the choices stay | P1 |
| UT-BRIEF-005 | Prompt | P5 | a text with phone number, email, link and an instruction | contacts replaced; the text is quoted as data | P1 |
| UT-BRIEF-006 | Questions | P5 | each mix of known and missing values; a product that has a price | at most two, product and goal first; not asked | P1 |
| API-AUDIENCE-001 | Own audiences | P5 | POST name only, PATCH, GET, list; wrong ages, name in use, rude word | defaults and changes; 422, 409, 422 | P1 |
| API-AUDIENCE-002 | Archive and restore an audience | P5 | archive, list, change, restore; the name taken meanwhile | hidden; 409; back; 409 | P1 |
| API-BRIEF-001 | Save and change a brief | P5 | product and goal; other buyers; PATCH | defaults that fit the buyers; only the sent fields change | P1 |
| API-BRIEF-002 | Refused briefs | P5 | offer without an offer; festival group without an occasion; product without photo or price; archived product or audience | 422; 422; 422 with the issues; 409 | P1 |
| API-BRIEF-003 | Briefs of others | P5 | another person's product, audience and brief; filter by product | 404; only those of the product | P1 |
| API-BRIEF-004 | Draft with an AI | P5 | one reply; a reply of the wrong shape; the chosen product; an own audience by name | one call, nothing stored; one repair; not in inferred_fields; used in place of a segment | P1 |
| API-BRIEF-005 | Draft without an AI, refused drafts | P5 | no provider, failing providers; empty, 1001 characters, rude, another person's product | 200 with source basic; 422, 422, 422, 404 | P1 |
| IT-DB-015 | Rules of the tables | P5 | both or no buyers, ages mixed up, unknown values | refused by the database | P1 |
| IT-DB-016 | Migration 0055 | P5 | down and up with audit events of both kinds | tables gone and back; the log stays | P1 |
| IT-DB-017 | Backup | P5 | export and restore in another account; an offer that is over; damaged entries | everything back; back; left out | P1 |
| IT-DB-018 | Deleting the account | P5 | delete an account with an audience and a brief | both gone; the log names them | P1 |
| UT-WEB-049 | Brief form | P5 | empty; offer without an offer; festival group; a day that is over; texts one longer than the API allows | asks for product, price, goal; asks for the offer; for the occasion; refused; refused | P1 |
| UT-WEB-050 | Audience form | P5 | name only; ages 12 and 40 to 30; 11 interests; name of 101 | sent with the usual choices; refused | P1 |
| UT-WEB-051 | Briefs page | P5 | no product; three answers; another price; product without a photo; change the buyers; restore with an archived product; axe | link to products; brief saved; price saved in the product first; not sent; sent; says why not; 0 violations | P1 |
| UT-WEB-052 | Free words | P5 | words that give five values; two questions; nothing understood; 429 | a chip for each that leads to its box and goes when it is changed; two at most, gone when answered; a sentence; the server's reason | P1 |
| UT-WEB-053 | Audiences tab | P5 | list, make one, Bangla page; axe | ages and place on the card; saved; Bangla digits; 0 violations | P1 |

## To approve: P5-08

The tests are in backend/tests/integration/test_ai_provider_usage.py, which is in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| IT-QUOTA-002 | AI budget after a restart | P5 | budget 2: two calls, a new router on the same database, a third call; the router that the app builds | 2 used; refused without asking the provider; it reads the same count | P1 |
| IT-QUOTA-003 | AI budget with parallel calls | P5 | 20 counts at once from two copies, budget 5 | exactly 5 succeed, 5 stored | P1 |
| IT-QUOTA-004 | Days and providers | P5 | the same call on two days; one provider without a limit; a budget of 0 | a row for each day and provider; always counted; no row | P1 |
| IT-QUOTA-005 | Counting and the call | P5 | look into the database during a call; a database that cannot count | already counted, no transaction open; provider not asked, basic text | P1 |
| IT-DB-019 | Table ai_provider_usage | P5 | migration 0056 up, down, up; a negative count | table there, gone, there; refused | P1 |

## To approve: P5-09

The tests are in backend/tests/unit/test_evaluate.py, which is in the baseline until the rows are approved. The briefs are in backend/tests/evaluation/.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-EVAL-001 | The set of briefs | P5 | read briefs.jsonl; put each brief into the form; look for the expected facts in the words | 50, half of them Bangla; all buyers, goals, festivals and formats; all fit; every fact is in the words | P1 |
| UT-EVAL-002 | What counts as valid | P5 | valid reply at once; after one, two and no more replies; a silent service; a second service | first, repaired, later, basic, no_reply; valid = first or repaired, over the briefs with a reply; unknown without one | P1 |
| UT-EVAL-003 | Health and budget of a run | P5 | two briefs with bad replies, then a good one; a budget of 1 for two briefs | the third is asked; the second gets no reply | P1 |
| UT-EVAL-004 | Reading compared with the words | P5 | right, missing, wrong and unsaid values | counted by field; the language of the words is no mistake | P1 |
| UT-EVAL-005 | Times and targets | P5 | 95th percentile; targets with a real AI, the stand-in and no number | a measured time; met or not met; "cannot say" for the other two | P1 |
| UT-EVAL-006 | A whole run | P5 | all briefs with the stand-in; a broken photo; a stopped run; a real run without keys | every ad drawn; exit 1; results so far are kept; exit 2 and no report | P1 |

## To approve: P5-11

The tests are in backend/tests/unit/test_designed_ads.py, which is in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-RND-022 | Golden pictures of the arrangements | P5 | draw 8 arrangements in 4 sizes, and a Bangla ad with a cutout on a picture | mean abs diff vs goldens < 1.5 | P1 |
| UT-RND-023 | Words stay in their slots | P5 | English and Bangla words in the 32 layouts; a price of 8 digits; centred layouts; high Bangla marks; empty pieces | inside the slot, whole, nothing overlaps; the price is never shortened; in the middle; below the slot's top; not drawn | P1 |
| UT-RND-024 | Scrim | P5 | dark, grey and striped pictures behind the words; plain and light ones; panel off; a colour of the seller's | contrast of 4.5 or more beside the letters; none where it is readable or switched off; the photo is not covered | P1 |
| UT-RND-025 | Shadow | P5 | a photo that stands free; one at the edge of the ad | darker right under it; nothing | P1 |
| UT-RND-026 | Cutout | P5 | a product with a clear background; the same format without clear parts | whole, clear parts stay clear, soft edge of 1 to 4 pixels, shadow under it, bytes unchanged; a normal photo | P1 |
| UT-RND-027 | Changes and damaged pictures | P5 | move, hide and recolour pieces, add a text; damaged photo, logo and background; draw twice; preview | as asked, inside the picture; three warnings and an ad; same bytes; 600 px | P1 |
| UT-RND-028 | From a stored scene to the picture | P5 | three variants of a plan as JSON, in both languages; unknown arrangement, fonts or version | three different pictures in the right size; SceneError | P1 |
| UT-PLAN-011 | What a variant shows | P5 | each goal with each reading level; brand with number, with page only, with neither | needed pieces always, optional ones in the goal's order up to the limit; number, page, nothing | P1 |

## To approve: P5-12

The tests are in web/src/features/ads/postLimits.test.ts and web/src/features/editor/components/PostCard.test.tsx, which are in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-POST-001 | A template for each platform | P5 | one product, five platforms, both languages | five different texts, each with the price and unit | P1 |
| UT-POST-002 | Length | P5 | every fact at its longest | Facebook at most 3000, Instagram and Reels 2200, WhatsApp 700; name, price and unit whole | P1 |
| UT-POST-003 | What is cut first | P5 | a long description and an order text on WhatsApp | the description is shorter, the order text is whole | P1 |
| UT-POST-004 | Hashtags | P5 | product, brand and features; a brand of digits; a name of symbols | only from these words; short features on Instagram and Reels; none on WhatsApp; none from digits or symbols | P1 |
| UT-POST-005 | No invented delivery | P5 | no delivery text; "Dhaka only" | no delivery line; the seller's words | P1 |
| UT-POST-006 | Length in the editor | P5 | change the platform; type | the length and the limit of the platform; the box takes no more | P2 |

## To approve: P5-13

The tests are in backend/tests/unit/test_backdrops.py and backend/tests/integration/test_backgrounds.py, which are in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-BG-001 | Colour families | P5 | reds, yellows, greens, blues, greys and tints | warm, green, cool or none | P2 |
| UT-BG-002 | A library picture that fits | P5 | other tone, colours, look, tags or occasion; two that fit; one already taken; the picture like a flag | only a fitting one, the best first, never twice; the flag-like one never by itself | P1 |
| UT-BG-003 | The painter's prompt | P5 | every size and variant | an empty surface where the product goes; no writing asked for; no product name, number or colour code | P1 |
| UT-BG-004 | Drawn backgrounds | P5 | every size; every look and occasion | size of the ad; same picture for the same seed; words can be read anywhere | P1 |
| UT-BG-005 | Writing in a painting | P5 | clear and vague answers; nobody to ask; a broken picture | yes, no, or no answer | P1 |
| UT-BG-006 | On the ad | P5 | a variant with a stored background | it is drawn behind the ad | P1 |
| IT-BG-001 | Order | P5 | a fitting library picture, a free allowance, a plan that wants it plain | library, painting, drawing; no transaction open while an AI works | P1 |
| IT-BG-002 | No usable painting | P5 | no painter; nobody to look; writing; vague answer; allowance used up; painter fails | a drawing each time; failures cost nothing; nothing is painted that nobody can check | P1 |
| IT-BG-003 | Files | P5 | paint and draw, then register | bytes stored; rows of kind background only with an ad | P1 |
| IT-BG-004 | A refused painting | P5 | a painting with writing | it is not stored | P1 |

## To approve: P5-14

The tests are in backend/tests/unit/test_background_library.py and backend/tests/integration/test_library_fill.py,
which are in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-LIB-001 | Themes and prompts | P5 | every look and occasion of the playbook | one theme each; six different prompts with an empty surface, the tone and no writing asked for; tags of one word | P1 |
| UT-LIB-002 | Tone and colours of a picture | P5 | dark, light, grey and coloured pictures | dark, light or in between; a strong colour that was not asked for is refused | P1 |
| UT-LIB-003 | The same picture | P5 | a smaller copy of lower quality; 100 other pictures | the same; all different | P1 |
| IT-LIB-001 | A night | P5 | three paintings left; a large budget | three pictures of three themes with tags, kind background_library, no workspace; six per theme, then nothing more is painted | P1 |
| IT-LIB-002 | Room for people | P5 | sellers painted three; texts used the budget | their paintings count; ten paintings and ten calls stay | P1 |
| IT-LIB-003 | Pictures not kept | P5 | writing; nobody can look; other colours; the same picture; a theme that keeps failing | nothing stored; the night ends when nobody can look; three tries per theme | P1 |
| IT-LIB-004 | When it stops | P5 | the painter fails; a person waits; midnight UTC | it stops after that picture; no secret in the log | P1 |
| IT-LIB-005 | When it runs | P5 | the hours of two days; the switch; no keys; nobody to look | once each evening from 20:00 UTC; never queued | P1 |
| IT-LIB-006 | Ads use the library | P5 | an Eid plan with a full library; pictures taken out | three different Eid pictures, the same each time; none that was taken out | P1 |
| IT-LIB-007 | The clean-up | P5 | a month later; one taken out eight days ago | the library stays; that one goes | P1 |
| IT-LIB-008 | Paintings are counted | P5 | paint for a plan; paint in the editor | one more for the site each time | P1 |
| IT-DB-020 | Table library_backgrounds | P5 | migration 0059 up, down, up; a look and an occasion together | table there, gone, there; refused | P1 |

## To approve: P5-19

The browser tests are in tests/e2e/test_page_policy.py, which is in the baseline until the row is approved. The API tests are in backend/tests/api/test_api_headers_csrf.py and carry
SEC-HDR-001 until then. Both rows belong in the catalogue next to SEC-HDR-001 (security.md) and E2E-SEC-001 (e2e-selenium.md).

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| SEC-HDR-003 | No inline styles in the policy | P5 | read the policy of the app, of an API answer and of a server without the built app; a page with two style blocks and a style attribute | no `'unsafe-inline'` anywhere; each block by its hash, the attribute not | P1 |
| E2E-SEC-002 | Every page works without inline styles | P5 | add a style block and a style attribute to a page by script; open every page signed out, as a seller and as an admin, in en and bn, light and dark; drag, type and change colours in the editor; crop a photo | the two added ones are refused and seen by the test; the browser reports nothing else as refused; a dragged piece moves on the screen | P1 |

## To approve: P5-16

The tests are in backend/tests/unit/test_cutout_picture.py, backend/tests/integration/test_cutouts.py, tests/e2e/test_cutout.py and web/src/features/editor/cutout.test.ts, which are in the baseline
until the rows are approved. The page's own behaviour is tested under UT-WEB-025, the compressed files under IT-WEB-001.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-CUT-001 | Only the outline is used | P5 | an outline with its own colours; a big and a turned photo | every visible point is the photo's; at most 1600 pixels, upright | P1 |
| UT-CUT-002 | Refused outlines | P5 | no clear parts, another shape, nothing left, nothing removed | each with its own reason | P1 |
| UT-CUT-003 | A real cut or a forged one | P5 | a cut of the photo; one with other colours | yes; no | P1 |
| IT-CUT-001 | A cutout next to the photo | P5 | upload an outline for a product | a file of the kind `cutout`, linked; the photo's bytes and hash unchanged | P1 |
| IT-CUT-002 | Refused | P5 | no picture, a wrong shape, an old photo, an archived product, another person | 422, 409, 404; nothing stored | P1 |
| IT-CUT-003 | A new photo or cutout | P5 | replace the photo; replace the cutout | the cutout is gone; the old one is a leftover for the clean-up | P1 |
| IT-CUT-004 | On an ad | P5 | make one with it, switch it off and on, check | another picture and a new version each time; checks verified; a changed photo or cutout is an issue | P1 |
| IT-CUT-005 | Suggested ads | P5 | suggestions for a product with a cutout | they show it | P1 |
| IT-CUT-006 | Backup | P5 | back up and restore, also with a forged cutout | it is back; the forged one is left out | P1 |
| IT-DB-022 | Column cutout_file_id | P5 | migration 0061 up, down, up | there, gone, there | P1 |
| UT-WEB-057 | Into and out of the model | P5 | pixels; answers of the model, also empty ones | the numbers it was trained with; a mask from 0 to 255; "no product was found" | P1 |
| UT-WEB-058 | Which way to run it | P5 | no card, an imitated one, little memory, a real one; no WebAssembly | WebGPU only for the last; no button | P1 |
| UT-WEB-059 | Remove background | P5 | a photo; WebGPU fails; both fail; a broken download | a smaller picture with clear parts, memory freed; the other way is used; a reason; it is not run | P1 |
| E2E-AD-010 | Remove a background with the real model | P5 | a saved ad: remove, keep, undo, on a computer and a phone | the background is clear, the product has the photo's colours, the photo is unchanged; checks verified each time | P1 |

## To approve: P5-15

E2E-AD-007 has its row and its test (tests/e2e/test_variants.py). The tests of the rows below are in backend/tests/integration/test_variants.py, backend/tests/unit/test_designed_ad_rules.py,
web/src/features/briefs/variants.test.tsx, web/src/features/editor/designedAd.test.ts and web/src/shared/api/jobs.test.ts, which are in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| IT-VAR-001 | One job, three ads | P5 | ask with and without `Prefer: respond-async` | three ads with different layouts, pictures and reasons; no ad is made; no transaction open while drawing; a reason about another background is left out | P1 |
| IT-VAR-002 | A pick | P5 | pick 2; pick it again; pick another; check, approve, edit, revert; after 25 hours; as another person; number 0, 4 or 2^31 | version 1 with the picture that was shown and its design; the same ad; another ad; every version keeps the design; 404; 404; 422 | P1 |
| IT-VAR-003 | Refused | P5 | an archived brief; a product without a price; too many in a day | 409, 422, 429; the first two cost nothing | P1 |
| IT-VAR-004 | Events | P5 | make twice, pick | one `regenerated` about the brief, one `picked` about the ad; an event about neither is refused | P1 |
| IT-VAR-005 | Thrown away | P5 | the daily job after 23 and 26 hours | nothing; all suggestions and the plans no ad was made from; the picked ad keeps its picture | P1 |
| IT-VAR-006 | Offer and contact in the check | P5 | an ad with the offer's number; change the offer; change the WhatsApp number | verified; issue; issue | P1 |
| IT-VAR-007 | What the editor gets | P5 | read a picked ad and an older one; move the badge; send words for it | design, badge and contact, or none; saved; 422 | P1 |
| IT-VAR-008 | Backup | P5 | back up and restore, also a damaged one | the ad names the restored design; a damaged link is left out | P1 |
| IT-DB-021 | Table ad_variants | P5 | migration 0060 up, down, up; rows that break its rules; delete the account | there, gone, there; refused; gone | P1 |
| UT-VER-020 | Badge and contact are checked | P5 | an invented number, a claim, another contact; a number of the offer | issues; none | P1 |
| UT-RND-029 | Arrangements in the render spec | P5 | build the spec | every arrangement of the playbook with its places | P1 |
| UT-RND-030 | Bigger letters | P5 | a headline of two lines at one and a half times the size | the letters grow with their place | P2 |
| UT-PLAN-012 | Reading level of an own audience | P5 | each level; a plan from before it was stored | as many texts as the level allows; still readable | P1 |
| UT-WEB-054 | The page of the suggestions | P5 | make, wait, fail, pick, pick too late, no AI, no brief, Bangla | the three with reasons; a message for each problem; the picked ad opens | P1 |
| UT-WEB-055 | A suggested ad in the editor | P5 | open, move the badge, change the size; an unknown arrangement | places and colours of its design; saved and loaded; the usual places | P1 |
| UT-WEB-056 | Waiting for a job | P5 | a short failure; a failed job; a missing one; one that never ends | goes on; says why; stops | P1 |

## To approve: P5-10

The tests are in backend/tests/unit/test_planner.py and backend/tests/integration/test_design_specs.py, which are in the baseline until the rows are approved.

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| UT-PLAN-001 | Choices for a brief | P5 | every group, goal and occasion; a brand with own colours and fonts; own audiences | at least three layouts that suit the goal; the brand's choices stay; the nearest group | P1 |
| UT-PLAN-002 | Prompt | P5 | a brief with contacts in notes, offer, tone and brand | facts and only the fitting part of the playbook; no contact | P1 |
| UT-PLAN-003 | A good reply | P5 | three valid variants; words the brand always uses; an occasion | colours, badge and button come from code; the words are in the text | P1 |
| UT-PLAN-004 | Small mistakes | P5 | an invented number in a reason; a background without tags or with a phone number; a dash that stands alone | replaced, or no mistake; the plan stays | P1 |
| UT-PLAN-005 | A wrong reply | P5 | a choice not offered, same layout twice, invented number, claim, too long, forbidden word, no Bangla, two variants | sent back once with place and reason | P1 |
| UT-PLAN-006 | Order of help | P5 | two bad replies from one service; from all | the next service; then the rules | P1 |
| UT-PLAN-007 | The rules | P5 | every group and goal without an AI, two times; long names; forbidden words | three valid variants, the same each time, facts only | P1 |
| UT-PLAN-008 | Offer and badge | P5 | offer words and last day in a text; discount, short and long offer, launch, restock | they are facts; the badge says what the facts say | P1 |
| UT-PLAN-009 | Reasons | P5 | a person who uses Bangla or English | in their language | P2 |
| UT-PLAN-010 | A check of the router | P5 | a reply with the right shape that the check refuses | one repair, then a failure of the service | P1 |
| IT-PLAN-001 | A stored plan | P5 | plan a brief | a row with brief, source and version; no transaction is open while the AI is asked | P1 |
| IT-PLAN-002 | Briefs that cannot be planned | P5 | a foreign, an unknown and an archived brief; a product without a price | 404, 409, 422 errors; the AI is not asked | P1 |
| IT-PLAN-003 | Links | P5 | link a design to another workspace's ad version; delete the brief; delete the account | refused; refused; the designs are gone | P1 |
| IT-PLAN-004 | Backup | P5 | restore designs, also damaged ones | the good ones are back with their new brief | P1 |
| IT-PLAN-005 | Migration 0057 | P5 | up, down, up | table and link come and go; the view on the ads stays | P1 |

## Approved and done: change of UT-IMG-006 (in unit.md since P5-18)

| ID | Field | Current | Approved | Why |
| --- | --- | --- | --- | --- |
| UT-IMG-006 | Steps | 599 x 800 product; 63 x 63 logo | 319 x 800 product; 599 x 800 product; 63 x 63 logo | |
| UT-IMG-006 | Expected | rejected; logo min 64 | 319 px: rejected, code too_small (hard minimum MIN_SIDE_PRODUCT_HARD = 320 on the short side); 599 px: accepted with warning low_resolution (recommended 600); logo below 64: rejected | Sellers reuse WhatsApp/Facebook-compressed photos and screenshot crops; the Facebook photo box is about 528 x 630, so 320-599 px still prints acceptably, while below 320 the ad is unusable. Matches the readiness rule "warn unless it makes the ad wrong". Approved in direction by the project owner 2026-12-18 |

The product upload passes `reject_below=MIN_SIDE_PRODUCT_HARD` (320). integration/test_profiles_api.py::test_small_product_image_is_accepted_with_a_warning
gets UT-IMG-006 and a photo of 400 px. The row changes in the same commit as the code, because a case in the catalogue has to pass as written.

## Approved: P8-16 finds or writes the tests, then moves the rows

| Proposed ID | Title | Phase | Steps | Expected | Pri |
| --- | --- | --- | --- | --- | --- |
| IT-APP-001 | No import-time app or engine | P2 | in a fresh interpreter import every `app.*` module except `app.main` | no engine is created and no app is built; `app.db.session` has no `engine`/`SessionLocal` | P1 |
| IT-APP-002 | Dependencies read the serving app | P2 | build two apps with different settings and storages; call /health and an upload on each | each answer uses its own app's settings and storage | P1 |
| IT-APP-003 | Lifespan owns its engine | P2 | start and stop an app built without resources; then one built with resources | the first disposes its engine at shutdown; the second leaves the given engine usable | P2 |
| UT-CFG-002 | Every old name still maps | P2 | for each of the 42 names in the pre-P2-02 `Settings`, set its env var | the value appears in exactly one group field | P1 |
| UT-CFG-003 | Old and prefixed env names | P2 | set `UPLOAD_DIR=/a`; then also `STORAGE_UPLOAD_DIR=/b` | first `settings.storage.upload_dir == "/a"`; with both, `"/b"` | P1 |
| UT-CAT-001 | Catalogue values are the stored strings | P2 | compare each enum member with the values in scene.py, the DB defaults and the schemas | identical sets; `Role.ADMIN == "admin"` | P2 |
| IT-UOW-003 | No email inside a transaction | P2 | sign-up, code and reset emails with a fake sender that looks at the session | no transaction is open when the sender is called | P1 |

Without an ID yet (P2-14; tagged API-AD-009, SEC-AUTHZ-001, SEC-ERR-001 or LINT-API-014 for now):

| Title | Expected | Status |
| --- | --- | --- |
| One error envelope | 401, 403, 404, 405, 413, 422 and 500 all have `error` with code, message, details and request id | approved |
| Cursor pages | following `next_cursor` gives every row once, in order; null on the last page; a new row in between repeats nothing | approved |
| Bad cursor or parameter | a cursor the API did not make, `offset`, `limit` 0 or 201: 422 | approved |
| Foreign cursor | another person's cursor shows only your own rows | approved |
| Operation names | every operation has a unique, chosen `operation_id` | approved |

Without an ID yet, from P2-08 to P3-08 (moved here from the pull request in P5-01; the tests carry the nearest existing ID for now):

| Task | Title | Steps | Expected |
| --- | --- | --- | --- |
| P2-08 | Refusal in a job | see the title | failed after one attempt, same status, code and detail as the request |
| P2-08 | Job without a worker | see the title | finished before the 202 is sent; a crash ends it as failed |
| P2-08 | Unknown job kind | see the title | does not block other jobs |
| P2-08 | Page polling | see the title | shows a failed job's reason; survives five lost polls; stops after five minutes |
| P2-10 | Unreadable picture warnings | draw with a photo or background that cannot be read | the picture is drawn, with a warning for each |
| P2-10 | Unreadable photo in the check | check an ad whose photo cannot be read | the ad check fails on the photo |
| P2-10 | Faults of our own | an error in our own drawing code | raised, never turned into a warning |
| P2-10 | One drawing at a time | several requests draw ads at once | drawn one after the other |
| P2-10 | Text shaping in the log | start the app | one line says whether Raqm is available; an error in production when it is not |
| P2-13 | Not ready | see the title | database or storage down: 503 `not_ready` naming the part, no connection details; `/health` stays 200 |
| P2-13 | Access line | see the title | route, status, duration, request id and user id; no query string or email |
| P2-13 | Error report | see the title | nothing without a DSN; with one, no exception message, log argument or variable |
| P2-15 | No outside call in a transaction (integration) | every service on and faked; sign-up, uploads, ads, backup, restore, deletion | no transaction is open at any storage, mail, DNS or AI call |
| P2-15 | Route shape (static) | read the functions in app/api/v1 | 15 lines or less each; no SQL, no commit |
| P2-15 | Account data (API) | export, import, delete, with wrong password, only admin and bad files | content restored as drafts; 400, 409 and 400 with nothing changed |
| P3-01 | Public id format (unit) | make ids 1 ms apart, and 1,000 in the same ms | version 7, starts with the time, later sorts later, all different |
| P3-01 | Naming convention (static) | read every constraint and index of the models | `pk_`, `fk_`, `uq_`, `ck_`, `ix_` plus the table name |
| P3-01 | Old and new database agree (integration) | upgrade a database with PostgreSQL's own names, and an empty one | same constraint names as the models |
| P3-01 | Previous code can still insert (integration) | insert without a public id after the migration | the database fills one in |
| P3-02 | Identity backfill (integration) | upgrade a database with a seller, an admin and a suspended account; change values; downgrade | every value moves over, and the changed ones move back |
| P3-02 | One account per mailbox (API) | sign up `rina.k@gmail.com`, then `RinaK+shop@googlemail.com` | 409 "already exists" |
| P3-02 | Session details (API) | sign up with a user agent | the user agent and a 64-character digest are stored, not the address |
| P3-03 | Foreign workspace header (API) | send another workspace's id, an unknown one and a malformed one to every workspace route | 404 with the same message |
| P3-03 | Several workspaces (API) | a member of two sends no header | 400 `workspace_required` |
| P3-03 | Previous code inserts (integration) | insert brand, product and ad without a workspace | they land in the owner's workspace |
| P3-03 | Leaving a workspace (API) | an editor deletes their account; an owner with members tries to | the editor's brands stay; the owner gets 409 |
| P3-04 | Duplicate names in old data (integration) | upgrade a database with "Shonar", "SHONAR" and "Shonar (2)" | the second becomes "SHONAR (3)", the others stay |
| P3-04 | Equal original price (API) | create a product with both prices 285; raise a price to its original price | 422 "must be higher" |
| P3-04 | Simultaneous list edits (integration) | two requests change the features of one product | one whole list is stored, never a mixture |
| P3-04 | Restore twice (API) | restore one backup two times | names in use get a number; archived rows keep theirs |
| P3-05 | Same photo twice (integration) | upload one photo to two products of a shop, and to another shop | one row per shop, bytes stored once |
| P3-05 | Two uploads at once (integration) | register one picture in two transactions at the same moment | both get the same row |
| P3-05 | File in use (integration) | delete a linked file; link a file of another workspace | the database refuses |
| P3-05 | Bytes first (integration) | fail after the bytes are stored | no row; the bytes are still there |
| P3-05 | Old drawings (API) | edit an ad, then delete the account | every drawing is gone; a photo another shop uses stays |
| P3-06 | Dry run (integration) | run without the setting | same numbers, nothing deleted |
| P3-06 | Deleted files (integration) | rows marked 6 and 8 days ago; marked but still linked | only the unlinked 8-day row goes, with its bytes |
| P3-06 | Shared bytes (integration) | one of two workspaces' rows expires | the row goes, the bytes stay |
| P3-06 | Upload during the clean-up (integration) | store the same picture again just before it is deleted | the bytes stay |
| P3-06 | Once a day (integration) | queue twice; while one waits; after 23 hours; later | one job a day |
| P3-07 | Going back (API) | approve v1; edit; revert to 1 | v3 with the words and picture of v1, draft, not approved; approve is 409 until it is checked |
| P3-07 | Going back, refused (API) | revert to an unknown version; to the current one | 404; 409, and the approval stays |
| P3-07 | Versions never change (integration) | change a stored version | refused |
| P3-07 | Two edits at once (integration, PostgreSQL) | two requests edit version 1 at the same moment | one version 2; the other request gets 409 |
| P3-07 | Replaced pictures (integration) | replace a photo that nothing, an ad, or another product shows; upload it again | marked only in the first case; the mark goes when it is used again |
| P3-08 | Old reports (migration) | upgrade reports with a clean, a failed, an unverifiable and an empty result, and one of content that is gone | runs with the same outcome; none for the last; every ad keeps its status |
| P3-08 | Downgrade after new runs (migration) | upgrade, check ads again, downgrade | old tables hold the new runs; `ads.status` is right; `updated_at` unchanged |
| P3-08 | Reader's rights (integration, PostgreSQL) | read the options of `v_ad_state` | `security_invoker` is on |
| P3-08 | Failed check after approval (API) | approve, change the price, check | `needs_fix`, not approved |

Tests in the baseline that still have no row: adsApi and photoPrep, the first four of cutout, postText, avatarCrop, model, Create and Terms on the web, and five
tests of test_api_signup_code.py. P8-16 drafts rows for them.
