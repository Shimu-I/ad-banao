# Every test in AdBanao: what it checks and how to run it by hand

This page lists every automated test in the repository, file by file: what the file checks, which catalogue cases it
implements, the command that runs it by hand, and the name of every test in it. The last sections cover the browser
and live scripts, the scanners, and step-by-step checks a person can do by hand in a browser.

It complements the catalogue in this folder: the catalogue ([README.md](README.md) and the files it lists) is the
contract, with one row per case (`UT-NORM-004`, `API-AUTH-012`, ...). This page is the map of the tests that exist.
No table here has an `ID` column, so `scripts/traceability.py` does not read
them as catalogue cases, and nothing here changes what the traceability gate requires.

Counted on commit `ae92246` (23 Dec 2026). On that commit `.venv/bin/python -m pytest backend/tests -m "not fuzz"`
gave 1272 passed, 12 skipped (they need PostgreSQL or the local S3 server), 3 expected failures (regression tests
for bugs that are still open, each naming the task that fixes it), in about 3.5 minutes on SQLite.

| Suite | Where | Files | Tests | Run all of it |
|---|---|---|---|---|
| Backend unit, API and integration (pytest) | `backend/tests/` | 81 | 1288 runs (with parameters) | `make test` |
| Web unit (Vitest) | `web/src/**/*.test.ts(x)` | 27 | 125 | `cd web && npm test` |
| Browser end to end (Selenium) | `tests/e2e/` | 7 | 16 | `make verify-e2e` |
| Postman / Newman | `tests/postman/` | 1 collection | 9 folders, 50 requests | `cd web && npm run test:api` |
| Browser and live scripts | `scripts/` | 11 | see section 5 | see section 5 |
| Scanners and static gates | `scripts/security_gate.py`, `scripts/verify.py` | | see section 6 | `make verify-security`, `make lint` |

## 1. Set up once

From the repository root (Linux, macOS or WSL; on Windows use `.venv\Scripts\python` for `.venv/bin/python`):

```bash
make setup                         # .venv with the pinned dev packages, git hooks, a .env from .env.example
cd web && npm ci && cd ..          # web packages: Vitest, Newman, axe-core
cd web && npm run build && cd ..   # web/dist, needed by the Selenium and page-shot checks
```

Without `make`, the same thing: `python3 -m venv .venv && .venv/bin/pip install --require-hashes -r
backend/requirements-dev.txt`. Docker is optional: with it, `make test-pg` and `make verify` use PostgreSQL and
`make verify-e2e` starts `compose.test.yml`; without it, SQLite and throw-away local servers are used and the summary
says so.

## 2. Run everything (the same commands CI runs)

| Command | What runs | About |
|---|---|---|
| `make verify-fast` | format, lint, types, import contracts, only the tests touched by your change | 1 min |
| `make verify` | all of the above, every backend and web test with coverage, Schemathesis, audits, traceability | 6 min |
| `make verify-e2e` | Newman, Selenium desktop and mobile, smoke test, demo users twice, admin checks | 8 min |
| `make verify-security` | Semgrep, pip-audit, npm audit, osv-scanner, gitleaks, Trivy, Hadolint, ZAP | 10 min |
| `make demo-tests` | evaluator mode: unit, API, Newman, Selenium in a visible Chrome, then `reports/index.html` | 6 min |
| `make evidence` | verify + verify-e2e, then the evidence site in `reports/site/` | 20 min |

Every command writes `reports/summary.md` (one line per step, the first failures with their case id and file:line)
and full reports under `reports/`. `python scripts/verify.py full --only "web"` or `--skip "schemathesis"` picks steps
by name.

## 3. Run one file, one test or one case by hand

| To run | Command |
|---|---|
| one backend file | `.venv/bin/python -m pytest backend/tests/unit/test_normalize.py -v` |
| one backend test | `.venv/bin/python -m pytest "backend/tests/unit/test_normalize.py::test_parse_price_exact" -v` |
| tests whose name contains a word | `.venv/bin/python -m pytest backend/tests -k "csrf" -v` |
| every test of one catalogue case | `.venv/bin/python -m pytest --tc UT-NORM-004 -v` (repeat `--tc`, or comma-separate ids) |
| backend tests on PostgreSQL | `make test-pg` (Docker), or `TEST_DATABASE_URL=postgresql://... .venv/bin/python -m pytest` |
| backend tests with coverage | `make coverage` (85% total, 95% for `app/domain`) |
| the Schemathesis fuzz test only | `.venv/bin/python -m pytest backend/tests/api -m fuzz -v` |
| read-only API tests against a live server | `.venv/bin/python -m pytest backend/tests/api --base-url https://adbanao.onrender.com` |
| one web file | `cd web && npx vitest run src/shared/api/csrf.test.ts` |
| web tests by name | `cd web && npx vitest run -t "CSRF"` |
| web tests in watch mode while you edit | `cd web && npx vitest` |
| one Selenium file | `.venv/bin/python -m pytest tests/e2e/test_auth.py -v` (stack at :8001, see 4.6) |
| one Postman folder | `cd web && npx newman run ../tests/postman/AdBanao.postman_collection.json -e ../tests/postman/local.postman_environment.json --folder Auth` |
| the traceability matrix | `make traceability`, then open `reports/traceability.html` |

Notes:

- Backend tests may only open network connections to this machine. Tests that need something missing (PostgreSQL, an
  S3 server, Linux memory readings) are skipped, not failed; CI runs them. `make s3-test-server` starts the local S3
  server the storage tests use.
- In a pytest run, `s` is a skipped test and `x` an expected failure; `-rs` prints why each was skipped.
- `random` and the model factories are reseeded before every test (the seed is in the pytest header), so a failure
  repeats when you run the test again on its own.

## 4. Every test file

Each block below says what the file checks, its case ids, how to run it, and (folded) the name of every test in it.
A test name in plain words is what the test proves: `test_an_edit_cancels_the_approval` checks that an edit cancels
the approval. "N cases" means the test runs N times with different inputs.

### 4.1 Backend unit tests (`backend/tests/unit/`)

Pure code with fakes: no server, no database (or an in-memory one), no network.

#### `backend/tests/unit/test_admin_domain.py`

**What it checks:** Admin rules without a database: date ranges and presets, percent change, admin email list and secret words, role and status safeguards, CSV formula defusing, and activity groups.

**Tests:** 14 test functions, 14 runs with parameters. **Case IDs:** UT-ADMIN-001, UT-ADMIN-002, UT-ADMIN-004, UT-ADMIN-003, UT-CSV-001, SEC-INJ-003.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_admin_domain.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_admin_domain.py::test_presets" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_presets`: Presets (UT-ADMIN-001)
- `test_custom_range_rules`: Custom range rules (UT-ADMIN-001)
- `test_previous_range_same_length_and_adjacent`: Previous range same length and adjacent (UT-ADMIN-001)
- `test_pct_change`: Pct change (UT-ADMIN-001)
- `test_fill_days_has_every_day`: Fill days has every day (UT-ADMIN-001)
- `test_admin_email_list`: Admin email list (UT-ADMIN-002)
- `test_admin_list_with_secret_words`: Admin list with secret words (UT-ADMIN-002)
- `test_secret_word_rules`: Secret word rules (UT-ADMIN-002)
- `test_demo_email`: Demo email (UT-ADMIN-004)
- `test_role_safeguards`: Role safeguards (UT-ADMIN-003)
- `test_status_safeguards`: Status safeguards (UT-ADMIN-003)
- `test_csv_cells_cannot_run_as_formulas`: Csv cells cannot run as formulas (UT-CSV-001, SEC-INJ-003)
- `test_event_groups_are_known_and_activity_excludes_failures`: Event groups are known and activity excludes failures (UT-ADMIN-004)
- `test_clean_detail`: Clean detail (UT-ADMIN-004)

</details>

#### `backend/tests/unit/test_ads_domain.py`

**What it checks:** Drawing a saved ad again: the scene keeps prices as text, sizes, backgrounds, missing photos, and the content hash and storage key.

**Tests:** 8 test functions, 11 runs with parameters. **Case IDs:** UT-AD-001, UT-RND-007, UT-RND-015, UT-AD-002, UT-RND-010, UT-AD-003, UT-AD-004, SEC-AUTHZ-003, UT-AD-005.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_ads_domain.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_ads_domain.py::test_the_scene_keeps_the_price_as_text_and_the_photo_key" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_scene_keeps_the_price_as_text_and_the_photo_key`: The scene keeps the price as text and the photo key (UT-AD-001)
- `test_a_scene_is_drawn_at_the_chosen_size`: A scene is drawn at the chosen size (UT-RND-007)
- `test_every_listed_background_exists_and_can_be_drawn`: Every listed background exists and can be drawn (4 cases; UT-RND-015)
- `test_an_unknown_background_is_refused_and_cannot_name_a_path`: An unknown background is refused and cannot name a path (UT-AD-002)
- `test_a_missing_photo_is_a_clear_error`: A missing photo is a clear error (UT-RND-010)
- `test_the_hash_changes_when_the_words_or_the_picture_change`: The hash changes when the words or the picture change (UT-AD-003)
- `test_the_picture_is_stored_under_a_key_made_from_its_own_hash`: The picture is stored under a key made from its own hash (UT-AD-004)
- `test_blank_text_means_not_given_and_unknown_fields_are_refused`: Blank text means not given and unknown fields are refused (SEC-AUTHZ-003, UT-AD-005)

</details>

#### `backend/tests/unit/test_ads_domain_cases.py`

**What it checks:** The UT-AD catalogue cases for the saved ad scene, written exactly as the catalogue says.

**Tests:** 4 test functions, 6 runs with parameters. **Case IDs:** UT-AD-001, UT-AD-002, UT-AD-003, UT-AD-004.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_ads_domain_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_ads_domain_cases.py::test_the_scene_keeps_the_price_it_was_made_with" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_scene_keeps_the_price_it_was_made_with`: The scene keeps the price it was made with (UT-AD-001)
- `test_an_unknown_choice_names_the_valid_options`: An unknown choice names the valid options (3 cases; UT-AD-002)
- `test_the_content_hash_follows_the_scene_and_the_png`: The content hash follows the scene and the png (UT-AD-003)
- `test_the_png_key_is_content_addressed_and_written_once`: The png key is content addressed and written once (UT-AD-004)

</details>

#### `backend/tests/unit/test_ads_scene_contract.py`

**What it checks:** What the saved scene holds and what render_scene hands to the renderer, including old scenes and missing pictures.

**Tests:** 11 test functions, 17 runs with parameters. **Case IDs:** UT-AD-001, UT-AD-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_ads_scene_contract.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_ads_scene_contract.py::test_the_scene_holds_every_fact_with_prices_as_text" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_scene_holds_every_fact_with_prices_as_text`: The scene holds every fact with prices as text (UT-AD-001)
- `test_optional_facts_become_empty_text`: Optional facts become empty text (UT-AD-001)
- `test_a_product_without_a_price_has_no_scene`: A product without a price has no scene (UT-AD-001)
- `test_unknown_choices_name_the_valid_ones`: Unknown choices name the valid ones (4 cases; UT-AD-002)
- `test_known_choices_pass`: Known choices pass (3 cases; UT-AD-002)
- `test_render_scene_draws_the_saved_words_and_prices_with_the_stored_pictures`: Render scene draws the saved words and prices with the stored pictures (UT-AD-001)
- `test_an_old_scene_without_optional_keys_still_draws`: An old scene without optional keys still draws (UT-AD-001)
- `test_an_ai_background_is_read_from_storage_without_its_prefix`: An ai background is read from storage without its prefix (UT-AD-001)
- `test_a_missing_picture_is_a_scene_error`: A missing picture is a scene error (2 cases; UT-AD-001)
- `test_a_scene_without_a_photo_key_is_a_scene_error`: A scene without a photo key is a scene error (UT-AD-001)
- `test_render_scene_checks_the_choices_first`: Render scene checks the choices first (UT-AD-002)

</details>

#### `backend/tests/unit/test_approve_goldens.py`

**What it checks:** Golden images change only through scripts/approve_goldens.py, which records who approved and why, and builds a review page.

**Tests:** 3 test functions, 3 runs with parameters. **Case IDs:** UT-RND-004.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_approve_goldens.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_approve_goldens.py::test_approval_copies_the_candidates_and_records_who_and_why" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_approval_copies_the_candidates_and_records_who_and_why`: Approval copies the candidates and records who and why (UT-RND-004)
- `test_approve_needs_candidates_and_a_reason`: Approve needs candidates and a reason (UT-RND-004)
- `test_review_page_shows_golden_candidate_and_diff`: Review page shows golden candidate and diff (UT-RND-004)

</details>

#### `backend/tests/unit/test_approve_goldens_isolation.py`

**What it checks:** The golden approval script never points at the real golden folders by default, so tests cannot overwrite them.

**Tests:** 2 test functions, 4 runs with parameters. **Case IDs:** REG-026, UT-RND-004.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_approve_goldens_isolation.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_approve_goldens_isolation.py::test_no_default_points_at_the_real_folders" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_no_default_points_at_the_real_folders`: No default points at the real folders (3 cases; REG-026, UT-RND-004)
- `test_patching_the_module_folders_keeps_an_approval_in_them`: Patching the module folders keeps an approval in them (REG-026, UT-RND-004)

</details>

#### `backend/tests/unit/test_backdrops.py`

**What it checks:** What stands behind a designed ad: which library picture fits, the prompt for the painter, backgrounds drawn by code, and the look for writing in a painting.

**Tests:** 13 test functions. **Case IDs:** none yet (proposed: UT-BG-001..006).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_backdrops.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_backdrops.py::test_a_colour_belongs_to_a_family_and_a_grey_or_a_tint_to_none" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_colour_belongs_to_a_family_and_a_grey_or_a_tint_to_none`: A colour belongs to a family and a grey or a tint to none
- `test_a_picture_fits_in_tone_colour_and_style`: A picture fits in tone colour and style
- `test_the_picture_of_the_occasion_is_only_for_it_and_the_best_one_wins`: The picture of the occasion is only for it and the best one wins
- `test_the_library_knows_the_looks_and_occasions_of_the_playbook_and_its_pictures_load`: The library knows the looks and occasions of the playbook and its pictures load
- `test_the_picture_like_a_flag_is_never_chosen_by_the_app`: The picture like a flag is never chosen by the app
- `test_what_a_variant_wants_comes_from_its_colours_look_occasion_and_tags`: What a variant wants comes from its colours look occasion and tags
- `test_the_prompt_leaves_an_empty_surface_where_the_product_goes`: The prompt leaves an empty surface where the product goes
- `test_the_prompt_never_names_the_product_or_its_price`: The prompt never names the product or its price
- `test_a_drawn_background_has_the_size_of_the_ad_and_is_the_same_every_time`: A drawn background has the size of the ad and is the same every time
- `test_words_can_be_read_anywhere_on_a_drawn_background`: Words can be read anywhere on a drawn background
- `test_an_ai_says_whether_a_picture_has_text_and_a_vague_answer_is_none`: An ai says whether a picture has text and a vague answer is none
- `test_nobody_to_look_or_a_broken_picture_is_no_answer`: Nobody to look or a broken picture is no answer
- `test_a_variant_is_drawn_on_the_background_it_got`: A variant is drawn on the background it got

</details>

#### `backend/tests/unit/test_cutout_picture.py`

**What it checks:** Cutting a product out of its own photo along an outline: colours only from the photo, refused outlines, a forged cut, and how an ad shows it.

**Tests:** 7 test functions. **Case IDs:** none yet (proposed: UT-CUT-001..003).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_cutout_picture.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_cutout_picture.py::test_only_the_outline_is_taken_and_every_colour_comes_from_the_photo" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_only_the_outline_is_taken_and_every_colour_comes_from_the_photo`: Only the outline is taken and every colour comes from the photo
- `test_a_big_photo_is_made_smaller_and_a_turned_one_stands_upright`: A big photo is made smaller and a turned one stands upright
- `test_parts_that_were_clear_in_the_photo_stay_clear`: Parts that were clear in the photo stay clear
- `test_an_outline_that_cannot_be_right_is_refused`: An outline that cannot be right is refused
- `test_a_cutout_is_recognised_and_a_changed_one_is_not`: A cutout is recognised and a changed one is not
- `test_a_plain_ad_shows_the_cutout_whole_on_its_own_colour`: A plain ad shows the cutout whole on its own colour
- `test_a_damaged_cutout_is_reported_like_a_damaged_photo`: A damaged cutout is reported like a damaged photo

</details>

#### `backend/tests/unit/test_designed_ad_rules.py`

**What it checks:** What the checks, the render spec and a plan know about the badge, the contact and the reading level of suggested ads.

**Tests:** 6 test functions. **Case IDs:** none yet (proposed: UT-VER-020, UT-RND-029, UT-RND-030, UT-PLAN-012).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_designed_ad_rules.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_designed_ad_rules.py::test_the_badge_and_the_contact_are_checked_like_the_headline" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_badge_and_the_contact_are_checked_like_the_headline`: The badge and the contact are checked like the headline
- `test_the_offer_of_the_brief_supports_a_number`: The offer of the brief supports a number
- `test_the_render_spec_lists_every_arrangement_with_its_places`: The render spec lists every arrangement with its places
- `test_bigger_letters_get_a_higher_place`: Bigger letters get a higher place
- `test_an_own_audience_gets_the_number_of_texts_it_can_read`: An own audience gets the number of texts it can read
- `test_a_plan_from_before_the_level_was_stored_still_reads`: A plan from before the level was stored still reads

</details>

#### `backend/tests/unit/test_background_library.py`

**What it checks:** What the library of backgrounds should hold (themes, prompts, tags), and how a painted picture is judged: tone, colours, and whether it is there already.

**Tests:** 8 test functions. **Case IDs:** none yet (proposed: UT-LIB-001..003).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_background_library.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_background_library.py::test_the_painter_is_told_the_tone_and_the_right_red" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_painter_is_told_the_tone_and_the_right_red`: The painter is told the tone and the right red
- `test_there_is_a_theme_for_every_look_and_every_occasion`: There is a theme for every look and every occasion
- `test_a_theme_has_a_different_prompt_for_each_of_its_pictures`: A theme has a different prompt for each of its pictures
- `test_tags_are_single_words_in_small_letters`: Tags are single words in small letters
- `test_the_tone_and_the_colours_of_a_picture`: The tone and the colours of a picture
- `test_a_picture_must_have_the_tone_and_no_strong_colour_nobody_asked_for`: A picture must have the tone and no strong colour nobody asked for
- `test_a_smaller_or_harder_pressed_copy_is_the_same_picture`: A smaller or harder pressed copy is the same picture
- `test_other_shapes_are_another_picture`: Other shapes are another picture

</details>

#### `backend/tests/unit/test_bangla_rendering.py`

**What it checks:** Bangla on an ad: joined letters against golden pictures, the taka sign, which font each part of a text uses, shortening, and reading the words back with Tesseract (skipped without its Bangla data, never in CI).

**Tests:** 9 test functions, 32 runs with parameters. **Case IDs:** UT-RND-005, UT-RND-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_bangla_rendering.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_bangla_rendering.py::test_raqm_is_active" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_raqm_is_active`: Raqm is active (UT-RND-005)
- `test_conjuncts_match_their_golden`: Conjuncts match their golden (10 cases; UT-RND-005)
- `test_a_conjunct_is_one_shape_and_not_letters_in_a_row`: A conjunct is one shape and not letters in a row (4 cases; UT-RND-005)
- `test_a_bangla_ad_matches_its_golden`: A Bangla ad matches its golden (UT-RND-005)
- `test_the_taka_sign_is_drawn_as_a_sign`: The taka sign is drawn as a sign (6 cases; UT-RND-005)
- `test_each_part_of_a_text_uses_the_font_that_has_its_letters`: Each part of a text uses the font that has its letters (UT-RND-005)
- `test_a_long_bangla_text_is_not_cut_inside_a_letter`: A long Bangla text is not cut inside a letter (UT-RND-005, UT-RND-001)
- `test_tesseract_reads_the_words_back`: Tesseract reads the words back (5 cases; UT-RND-005)
- `test_words_drawn_without_shaping_are_not_read_back`: Words drawn without shaping are not read back (3 cases; UT-RND-005)

</details>

#### `backend/tests/unit/test_brand_profile.py`

**What it checks:** The brand profile without a database: WhatsApp numbers, limits of the form, font pairs, contacts as facts, and the colours of a logo.

**Tests:** 14 test functions. **Case IDs:** none yet (proposed: UT-BRAND-001..005).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_brand_profile.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_brand_profile.py::test_every_way_to_write_a_mobile_number_gives_the_same_number" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_way_to_write_a_mobile_number_gives_the_same_number`: Every way to write a mobile number gives the same number
- `test_a_number_of_another_country_needs_its_code`: A number of another country needs its code
- `test_a_number_that_is_not_whole_is_refused`: A number that is not whole is refused
- `test_the_form_cleans_what_is_typed`: The form cleans what is typed
- `test_the_form_refuses_what_does_not_fit`: The form refuses what does not fit
- `test_the_font_pairs_are_those_of_the_playbook`: The font pairs are those of the playbook
- `test_words_may_repeat_the_contacts_of_the_brand`: Words may repeat the contacts of the brand
- `test_other_contacts_and_promises_are_still_refused`: Other contacts and promises are still refused
- `test_the_colours_come_with_the_most_common_first`: The colours come with the most common first
- `test_a_clear_ground_is_no_colour`: A clear ground is no colour
- `test_there_are_at_most_five_and_no_two_look_alike`: There are at most five and no two look alike
- `test_a_photo_like_logo_gives_a_few_colours_too`: A photo like logo gives a few colours too
- `test_every_kind_of_accepted_picture_can_be_read`: Every kind of accepted picture can be read
- `test_the_colours_of_a_cmyk_jpeg_are_read`: The colours of a cmyk jpeg are read

</details>

#### `backend/tests/unit/test_briefs.py`

**What it checks:** Audiences and briefs without a database: limits of the forms, what is read from free words, and what is asked.

**Tests:** 18 test functions. **Case IDs:** REG-042; the others none yet (proposed: UT-BRIEF-001..006).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_briefs.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_briefs.py::test_goals_segments_and_occasions_are_those_of_the_playbook" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_goals_segments_and_occasions_are_those_of_the_playbook`: Goals segments and occasions are those of the playbook
- `test_an_audience_needs_only_a_name`: An audience needs only a name
- `test_an_audience_that_does_not_fit_is_refused`: An audience that does not fit is refused
- `test_a_change_cannot_empty_what_an_audience_must_have`: A change cannot empty what an audience must have
- `test_a_brief_that_does_not_fit_is_refused`: A brief that does not fit is refused
- `test_a_brief_cannot_move_to_another_product`: A brief cannot move to another product
- `test_rules_read_what_is_plainly_said`: Rules read what is plainly said
- `test_a_percentage_is_no_price`: A percentage is no price (REG-042)
- `test_a_part_of_a_word_says_nothing`: A part of a word says nothing
- `test_names_are_found_as_whole_words_and_the_longest_wins`: Names are found as whole words and the longest wins
- `test_choices_and_quotes_of_the_ai_are_kept`: Choices and quotes of the ai are kept
- `test_facts_that_the_seller_did_not_write_are_dropped`: Facts that the seller did not write are dropped
- `test_a_price_in_another_currency_is_not_taken`: A price in another currency is not taken
- `test_the_festival_segment_needs_a_festival`: The festival segment needs a festival
- `test_the_prompt_quotes_the_words_as_data_and_hides_contacts`: The prompt quotes the words as data and hides contacts
- `test_only_what_is_missing_is_asked_and_never_more_than_two_things`: Only what is missing is asked and never more than two things
- `test_what_the_product_already_says_is_not_asked`: What the product already says is not asked
- `test_an_offer_cannot_end_before_today`: An offer cannot end before today

</details>

#### `backend/tests/unit/test_check_commit_msg.py`

**What it checks:** scripts/check_commit_msg.py: commit subjects must be Conventional Commits with a task id; checks hook, PR title and commit range modes.

**Tests:** 9 test functions, 26 runs with parameters. **Case IDs:** LINT-ALL-024.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_check_commit_msg.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_check_commit_msg.py::test_valid_subjects_pass" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_valid_subjects_pass`: Valid subjects pass (6 cases; LINT-ALL-024)
- `test_invalid_subjects_are_rejected_with_a_reason`: Invalid subjects are rejected with a reason (10 cases; LINT-ALL-024)
- `test_subjects_git_writes_itself_are_accepted`: Subjects git writes itself are accepted (4 cases; LINT-ALL-024)
- `test_comments_and_verbose_diff_are_ignored`: Comments and verbose diff are ignored (LINT-ALL-024)
- `test_body_needs_a_blank_line_after_the_subject`: Body needs a blank line after the subject (LINT-ALL-024)
- `test_empty_message_is_rejected`: Empty message is rejected (LINT-ALL-024)
- `test_hook_mode_exit_codes`: Hook mode exit codes (LINT-ALL-024)
- `test_text_mode_checks_a_pull_request_title`: Text mode checks a pull request title (LINT-ALL-024)
- `test_range_mode_checks_each_non_merge_commit`: Range mode checks each non merge commit (LINT-ALL-024)

</details>

#### `backend/tests/unit/test_check_todos.py`

**What it checks:** Every TODO or FIXME in the code names a task id.

**Tests:** 3 test functions, 11 runs with parameters. **Case IDs:** LINT-ALL-007.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_check_todos.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_check_todos.py::test_tagged_markers_with_known_tasks_pass" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_tagged_markers_with_known_tasks_pass`: Tagged markers with known tasks pass (4 cases; LINT-ALL-007)
- `test_untagged_markers_or_unknown_tasks_fail_with_file_and_line`: Untagged markers or unknown tasks fail with file and line (6 cases; LINT-ALL-007)
- `test_the_repository_has_no_untagged_markers`: The repository has no untagged markers (LINT-ALL-007)

</details>

#### `backend/tests/unit/test_config_paths.py`

**What it checks:** The .env file is read from the repository root.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** UT-CFG-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_config_paths.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_config_paths.py::test_env_file_is_in_the_repository_root" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_env_file_is_in_the_repository_root`: Env file is in the repository root (UT-CFG-001)

</details>

#### `backend/tests/unit/test_csv_export_cases.py`

**What it checks:** CSV export puts a quote in front of cells that a spreadsheet could run as a formula, and leaves plain cells alone.

**Tests:** 2 test functions, 7 runs with parameters. **Case IDs:** UT-CSV-001, SEC-INJ-003.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_csv_export_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_csv_export_cases.py::test_a_cell_that_could_run_as_a_formula_gets_a_quote" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_cell_that_could_run_as_a_formula_gets_a_quote`: A cell that could run as a formula gets a quote (6 cases; UT-CSV-001, SEC-INJ-003)
- `test_a_plain_cell_is_unchanged`: A plain cell is unchanged (UT-CSV-001)

</details>

#### `backend/tests/unit/test_db_url.py`

**What it checks:** Database URLs get the right driver (psycopg for PostgreSQL), old postgres:// URLs are rewritten, SQLite is detected.

**Tests:** 6 test functions, 6 runs with parameters. **Case IDs:** UT-DB-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_db_url.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_db_url.py::test_postgresql_url_gets_psycopg_driver" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_postgresql_url_gets_psycopg_driver`: Postgresql url gets psycopg driver (UT-DB-001)
- `test_legacy_postgres_scheme_is_rewritten`: Legacy postgres scheme is rewritten (UT-DB-001)
- `test_explicit_driver_is_left_alone`: Explicit driver is left alone (UT-DB-001)
- `test_sqlite_url_is_left_alone`: Sqlite url is left alone (UT-DB-001)
- `test_surrounding_whitespace_is_stripped`: Surrounding whitespace is stripped (UT-DB-001)
- `test_sqlite_detection`: Sqlite detection (UT-DB-001)

</details>

#### `backend/tests/unit/test_demo_tests.py`

**What it checks:** scripts/demo_tests.py reads JUnit results and builds reports/index.html and reports/summary.md.

**Tests:** 6 test functions, 6 runs with parameters. **Case IDs:** LINT-ALL-025.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_demo_tests.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_demo_tests.py::test_junit_counts" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_junit_counts`: Junit counts (LINT-ALL-025)
- `test_missing_junit_means_not_run`: Missing junit means not run (LINT-ALL-025)
- `test_index_links_every_report_with_commit_and_date`: Index links every report with commit and date (LINT-ALL-025)
- `test_summary_lists_suites_and_first_failures`: Summary lists suites and first failures (LINT-ALL-025)
- `test_index_without_a_sonar_scan_says_how_to_run_one`: Index without a sonar scan says how to run one (LINT-ALL-025)
- `test_index_shows_the_last_sonar_scan`: Index shows the last sonar scan (LINT-ALL-025)

</details>

#### `backend/tests/unit/test_email_policy.py`

**What it checks:** The sign-up email rules: syntax, disposable domains, allow and block lists, missing MX or A records, DNS timeouts, typo suggestions, special-use domains and plus addressing.

**Tests:** 14 test functions, 26 runs with parameters. **Case IDs:** UT-EMAIL-001, UT-EMAIL-002, UT-EMAIL-003, UT-EMAIL-004, UT-EMAIL-005, UT-EMAIL-006, UT-EMAIL-007, UT-EMAIL-008, UT-EMAIL-009, UT-EMAIL-010.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_email_policy.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_email_policy.py::test_normalisation_lowers_the_domain_and_gmail_local_part" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_normalisation_lowers_the_domain_and_gmail_local_part`: Normalisation lowers the domain and gmail local part (UT-EMAIL-001)
- `test_syntax_rejects`: Syntax rejects (5 cases; UT-EMAIL-002)
- `test_disposable_domain_rejected`: Disposable domain rejected (2 cases; UT-EMAIL-003)
- `test_allow_list_beats_block_list`: Allow list beats block list (UT-EMAIL-004)
- `test_no_mx_and_no_a_is_undeliverable`: No mx and no a is undeliverable (UT-EMAIL-005)
- `test_domain_without_mx_but_with_a_record_is_deliverable`: Domain without mx but with a record is deliverable (UT-EMAIL-005)
- `test_null_mx_is_undeliverable`: Null mx is undeliverable (UT-EMAIL-006)
- `test_dns_timeout_accepts_with_unknown_deliverability`: Dns timeout accepts with unknown deliverability (UT-EMAIL-007)
- `test_typo_needs_confirmation`: Typo needs confirmation (2 cases; UT-EMAIL-008)
- `test_no_typo_suggestion_for_real_or_distant_domains`: No typo suggestion for real or distant domains (4 cases; UT-EMAIL-008)
- `test_special_use_domains_rejected_in_production`: Special use domains rejected in production (4 cases; UT-EMAIL-009)
- `test_adbanao_test_allowed_outside_production_without_dns`: Adbanao test allowed outside production without dns (UT-EMAIL-009)
- `test_reserved_invalid_domain_is_undeliverable_without_dns`: Reserved invalid domain is undeliverable without dns (UT-EMAIL-005)
- `test_plus_addressing_accepted_with_gmail_canonical_form`: Plus addressing accepted with gmail canonical form (UT-EMAIL-010)

</details>

#### `backend/tests/unit/test_price_format.py`

**What it checks:** One way to write a price: in both languages, on the ad, and in the price check; and the post text for Instagram.

**Tests:** 5 test functions. **Case IDs:** UT-FMT-004.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_price_format.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_price_format.py::test_a_price_is_written_in_one_way" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_price_is_written_in_one_way`: A price is written in one way (10 cases; UT-FMT-004)
- `test_the_ad_shows_the_price_in_the_digits_of_its_language`: The ad shows the price in the digits of its language (2 cases; UT-FMT-004)
- `test_the_price_check_reads_both_kinds_of_digits_on_a_bangla_ad`: The price check reads both kinds of digits on a bangla ad (2 cases; UT-FMT-004)
- `test_the_price_check_still_finds_another_price`: The price check still finds another price (5 cases; UT-FMT-004)
- `test_the_post_for_instagram_is_kept_with_the_others`: The post for instagram is kept with the others (UT-FMT-004)

</details>

#### `backend/tests/unit/test_designed_ads.py`

**What it checks:** Ads drawn in the playbook's arrangements: golden pictures, words in their slots, the scrim, shadows and cutouts, and the way from a plan to the picture.

**Tests:** 25 test functions. **Case IDs:** none yet (proposed: UT-RND-022..028, UT-PLAN-011); REG-045.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_designed_ads.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_designed_ads.py::test_every_arrangement_matches_its_golden" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_arrangement_matches_its_golden`: Every arrangement matches its golden
- `test_a_bangla_ad_with_a_cutout_on_a_picture_matches_its_golden`: A bangla ad with a cutout on a picture matches its golden
- `test_the_words_stay_in_their_slots_and_are_whole`: The words stay in their slots and are whole
- `test_a_long_price_gets_smaller_and_is_never_shortened`: A long price gets smaller and is never shortened
- `test_the_high_marks_of_a_bangla_line_stay_below_the_piece_above`: The high marks of a bangla line stay below the piece above
- `test_centred_arrangements_centre_their_words`: Centred arrangements centre their words
- `test_pieces_without_words_or_that_the_goal_leaves_out_are_not_drawn`: Pieces without words or that the goal leaves out are not drawn
- `test_words_on_a_picture_that_is_too_close_get_a_scrim`: Words on a picture that is too close get a scrim
- `test_a_scrim_measures_the_place_and_not_the_average`: A scrim measures the place and not the average
- `test_there_is_no_scrim_where_the_words_can_be_read`: There is no scrim where the words can be read
- `test_the_seller_can_turn_the_scrim_off_and_a_colour_of_their_own_gets_one`: The seller can turn the scrim off and a colour of their own gets one
- `test_a_scrim_never_covers_the_product`: A scrim never covers the product
- `test_a_free_standing_photo_has_a_shadow_under_it_and_one_at_the_edge_has_none`: A free standing photo has a shadow under it and one at the edge has none
- `test_a_cutout_is_shown_whole_with_a_soft_edge_and_a_shadow_where_it_stands`: A cutout is shown whole with a soft edge and a shadow where it stands
- `test_a_clear_format_without_clear_parts_is_a_normal_photo`: A clear format without clear parts is a normal photo
- `test_the_sellers_own_placement_works_on_an_arrangement`: The sellers own placement works on an arrangement
- `test_damaged_pictures_are_named_and_the_ad_is_drawn`: Damaged pictures are named and the ad is drawn
- `test_the_same_scene_gives_the_same_bytes_and_a_preview_is_smaller`: The same scene gives the same bytes and a preview is smaller
- `test_each_variant_of_a_plan_is_drawn_from_plain_data`: Each variant of a plan is drawn from plain data
- `test_a_design_nobody_knows_is_a_clear_error`: A design nobody knows is a clear error
- `test_a_variant_becomes_a_scene_with_its_words_and_choices`: A variant becomes a scene with its words and choices
- `test_a_reader_never_gets_more_texts_than_the_reading_level_allows`: A reader never gets more texts than the reading level allows
- `test_optional_pieces_go_in_the_order_of_the_goal_and_empty_ones_take_no_place`: Optional pieces go in the order of the goal and empty ones take no place
- `test_without_a_number_the_page_is_the_contact_and_without_both_there_is_none`: Without a number the page is the contact and without both there is none
- `test_a_hidden_added_text_is_not_drawn_on_an_arrangement`: A hidden added text is not drawn on an arrangement (REG-045)

</details>

#### `backend/tests/unit/test_evaluate.py`

**What it checks:** The 50 briefs and `scripts/evaluate.py`: every brief fits the form, what counts as a valid reply, times and targets, a whole run with a stand-in AI, the checks and repairs of ads with errors put in, and the sheets for raters.

**Tests:** 27 test functions. **Case IDs:** none yet (proposed: UT-EVAL-001..009).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_evaluate.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_evaluate.py::test_the_set_has_fifty_briefs_over_all_groups_goals_festivals_and_formats" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_set_has_fifty_briefs_over_all_groups_goals_festivals_and_formats`: The set has fifty briefs over all groups goals festivals and formats
- `test_each_brief_fits_the_form_and_its_expected_reading_fits_its_words`: Each brief fits the form and its expected reading fits its words
- `test_the_outcome_says_how_many_replies_it_took`: The outcome says how many replies it took
- `test_a_second_service_after_a_bad_one_counts_as_later_but_after_a_silent_one_as_first`: A second service after a bad one counts as later but after a silent one as first
- `test_a_service_with_two_bad_briefs_is_still_asked_for_the_third`: A service with two bad briefs is still asked for the third
- `test_the_daily_budget_holds_over_the_whole_run`: The daily budget holds over the whole run
- `test_the_rate_leaves_out_unanswered_briefs_and_is_unknown_without_answers`: The rate leaves out unanswered briefs and is unknown without answers
- `test_a_reading_is_compared_field_by_field`: A reading is compared field by field
- `test_the_95th_percentile_is_a_measured_time`: The 95th percentile is a measured time
- `test_a_target_is_never_met_by_the_stand_in_or_without_a_number`: A target is never met by the stand in or without a number
- `test_a_run_over_all_briefs_with_the_stand_in_draws_every_ad`: A run over all briefs with the stand in draws every ad
- `test_a_picture_that_cannot_be_drawn_fails_the_run`: A picture that cannot be drawn fails the run
- `test_only_the_ai_steps_asked_for_run`: Only the ai steps asked for run
- `test_the_reason_for_a_repair_is_in_the_report`: The reason for a repair is in the report
- `test_what_was_measured_is_kept_when_the_run_is_stopped`: What was measured is kept when the run is stopped
- `test_a_real_run_without_keys_is_refused_and_writes_nothing`: A real run without keys is refused and writes nothing
- `test_every_error_that_is_put_in_is_found_and_stops_the_approval`: Every error that is put in is found and stops the approval
- `test_an_error_with_a_repair_is_repaired_and_the_others_stay`: An error with a repair is repaired and the others stay
- `test_the_ads_as_they_were_made_are_checked_first_and_can_be_approved`: The ads as they were made are checked first and can be approved
- `test_the_repair_rate_counts_problems_and_is_unknown_without_any`: The repair rate counts problems and is unknown without any
- `test_the_summary_has_the_blocking_rate`: The summary has the blocking rate
- `test_an_error_that_no_rule_finds_fails_the_run`: An error that no rule finds fails the run
- `test_a_repair_gets_words_from_the_facts_of_that_moment`: A repair gets words from the facts of that moment
- `test_the_plans_of_an_earlier_run_are_used_again_without_an_ai`: The plans of an earlier run are used again without an ai
- `test_an_earlier_run_without_plans_is_refused`: An earlier run without plans is refused
- `test_raters_get_numbered_pictures_and_do_not_see_how_they_were_made`: Raters get numbered pictures and do not see how they were made
- `test_a_new_set_of_sheets_replaces_the_old_one_and_nothing_else`: A new set of sheets replaces the old one and nothing else

</details>

#### `backend/tests/unit/test_evidence_site.py`

**What it checks:** scripts/evidence_site.py builds the evidence site from reports/, says honestly what did not run, turns badges red on failures, and opens offline.

**Tests:** 12 test functions, 20 runs with parameters. **Case IDs:** LINT-ALL-020, LINT-ALL-021.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_evidence_site.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_evidence_site.py::test_site_has_index_badges_and_every_report" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_site_has_index_badges_and_every_report`: Site has index badges and every report (LINT-ALL-020)
- `test_allure_gets_selenium_results_and_the_other_suites_junit`: Allure gets selenium results and the other suites junit (LINT-ALL-020)
- `test_missing_reports_say_not_run_never_passed`: Missing reports say not run never passed (LINT-ALL-020)
- `test_failures_turn_badges_red`: Failures turn badges red (LINT-ALL-020)
- `test_build_fails_without_allure_or_when_allure_fails`: Build fails without allure or when allure fails (LINT-ALL-020)
- `test_remote_loads_are_found`: Remote loads are found (9 cases; LINT-ALL-021)
- `test_links_and_local_files_are_not_remote_loads`: Links and local files are not remote loads (LINT-ALL-021)
- `test_newman_htmlextra_copy_keeps_the_content_and_drops_cdn_tags`: Newman htmlextra copy keeps the content and drops cdn tags (LINT-ALL-021)
- `test_whole_site_opens_offline`: Whole site opens offline (LINT-ALL-021)
- `test_build_fails_when_a_report_would_load_from_another_host`: Build fails when a report would load from another host (LINT-ALL-021)
- `test_web_coverage_falls_back_to_lcov`: Web coverage falls back to lcov (LINT-ALL-020)
- `test_web_coverage_with_nothing_measured_is_not_called_not_run`: Web coverage with nothing measured is not called not run (LINT-ALL-020)

</details>

#### `backend/tests/unit/test_flaky_rerun.py`

**What it checks:** scripts/verify.py reruns failed tests once; a test that passes on rerun is reported as flaky and still fails the step.

**Tests:** 6 test functions, 6 runs with parameters. **Case IDs:** LINT-ALL-022.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_flaky_rerun.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_flaky_rerun.py::test_a_test_that_passes_on_rerun_is_flaky_and_still_fails_the_step" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_test_that_passes_on_rerun_is_flaky_and_still_fails_the_step`: A test that passes on rerun is flaky and still fails the step (LINT-ALL-022)
- `test_flaky_shows_in_the_summary`: Flaky shows in the summary (LINT-ALL-022)
- `test_a_failure_that_stays_is_not_called_flaky`: A failure that stays is not called flaky (LINT-ALL-022)
- `test_more_than_the_limit_of_failures_is_not_rerun`: More than the limit of failures is not rerun (LINT-ALL-022)
- `test_the_rerun_command_keeps_the_tests_and_drops_coverage_testmon_and_allure`: The rerun command keeps the tests and drops coverage testmon and allure (LINT-ALL-022)
- `test_pytest_steps_record_their_failures_for_the_rerun`: Pytest steps record their failures for the rerun (LINT-ALL-022)

</details>

#### `backend/tests/unit/test_generation.py`

**What it checks:** AI ad text: money formatting, the prompt, reading replies, length limits, provider order (Gemini then Groq), retry on invented prices, basic text when AI fails, and fake AI refused in production.

**Tests:** 18 test functions, 22 runs with parameters. **Case IDs:** UT-FMT-001, UT-FMT-002, UT-GEN-001, UT-GEN-002, UT-GEN-003, UT-GEN-004, UT-GEN-008, UT-GEN-005, UT-GEN-007, UT-GEN-006, UT-GEN-009, UT-GEN-010, UT-GEN-014, UT-GEN-015, UT-GEN-016, SEC-CFG-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_generation.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_generation.py::test_money_formatting" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_money_formatting`: Money formatting (UT-FMT-001, UT-FMT-002)
- `test_prompt_contains_facts_and_data_warning`: Prompt contains facts and data warning (UT-GEN-001)
- `test_parse_reply_variants`: Parse reply variants (UT-GEN-002)
- `test_parse_reply_rejects_bad_replies`: Parse reply rejects bad replies (5 cases; UT-GEN-003, UT-GEN-004)
- `test_length_limits`: Length limits (UT-GEN-008)
- `test_first_good_provider_wins`: First good provider wins (UT-GEN-005)
- `test_invented_price_is_retried_then_next_provider_used`: Invented price is retried then next provider used (UT-GEN-007)
- `test_provider_error_skips_retry`: Provider error skips retry (UT-GEN-006)
- `test_all_providers_failing_gives_labelled_basic_text`: All providers failing gives labelled basic text (UT-GEN-006)
- `test_no_providers_gives_basic_text`: No providers gives basic text (UT-GEN-009)
- `test_basic_copy_passes_its_own_grounding_check`: Basic copy passes its own grounding check (UT-GEN-010)
- `test_basic_copy_mentions_discount`: Basic copy mentions discount (UT-GEN-010)
- `test_default_models_are_live_models`: Default models are live models (UT-GEN-014)
- `test_providers_are_tried_gemini_then_groq`: Providers are tried gemini then groq (UT-GEN-015)
- `test_parse_reply_ignores_a_reasoning_field`: Parse reply ignores a reasoning field (UT-GEN-002)
- `test_groq_reply_with_reasoning_uses_the_content_and_asks_for_json`: Groq reply with reasoning uses the content and asks for json (UT-GEN-016)
- `test_ai_fake_writes_grounded_text_from_the_facts_only`: Ai fake writes grounded text from the facts only (UT-GEN-015)
- `test_ai_fake_is_refused_in_production`: Ai fake is refused in production (SEC-CFG-001)

</details>

#### `backend/tests/unit/test_generation_cases.py`

**What it checks:** The UT-GEN and UT-FMT catalogue cases for AI text and money formatting.

**Tests:** 13 test functions, 14 runs with parameters. **Case IDs:** UT-FMT-001, UT-FMT-002, UT-FMT-003, UT-GEN-001, UT-GEN-002, UT-GEN-003, UT-GEN-004, UT-GEN-005, UT-GEN-006, UT-GEN-007, UT-GEN-008, UT-GEN-009, UT-GEN-010.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_generation_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_generation_cases.py::test_bdt_integer" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_bdt_integer`: Bdt integer (UT-FMT-001)
- `test_a_fraction_is_kept`: A fraction is kept (UT-FMT-002)
- `test_an_unknown_currency_is_written_as_its_code`: An unknown currency is written as its code (UT-FMT-003)
- `test_the_prompt_quotes_the_facts_as_data`: The prompt quotes the facts as data (UT-GEN-001)
- `test_a_fenced_json_reply_is_parsed_and_whitespace_collapsed`: A fenced json reply is parsed and whitespace collapsed (UT-GEN-002)
- `test_a_missing_key_is_a_provider_error`: A missing key is a provider error (UT-GEN-003)
- `test_a_reply_that_is_not_json_is_a_provider_error`: A reply that is not json is a provider error (UT-GEN-004)
- `test_the_first_provider_wins`: The first provider wins (UT-GEN-005)
- `test_failover_to_the_next_provider`: Failover to the next provider (UT-GEN-006)
- `test_an_ungrounded_reply_is_retried_then_rejected`: An ungrounded reply is retried then rejected (UT-GEN-007)
- `test_a_headline_over_the_limit_is_rejected`: A headline over the limit is rejected (UT-GEN-008)
- `test_no_providers_gives_basic_copy_and_says_ai_is_off`: No providers gives basic copy and says ai is off (UT-GEN-009)
- `test_basic_copy_in_english_and_bangla`: Basic copy in english and bangla (2 cases; UT-GEN-010)

</details>

#### `backend/tests/unit/test_generation_contract.py`

**What it checks:** The exact prompt, reply parsing, basic fallback text and warnings for AI ad text.

**Tests:** 20 test functions, 67 runs with parameters. **Case IDs:** UT-FMT-001, UT-FMT-002, UT-FMT-003, UT-GEN-001, UT-GEN-002, UT-GEN-003, UT-GEN-004, UT-GEN-008, UT-GEN-010, UT-GEN-005, UT-GEN-006, UT-GEN-007, UT-GEN-009.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_generation_contract.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_generation_contract.py::test_money" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_money`: Money (9 cases; UT-FMT-001, UT-FMT-002, UT-FMT-003)
- `test_the_prompt_is_the_rules_then_every_fact_as_json`: The prompt is the rules then every fact as json (UT-GEN-001)
- `test_missing_facts_are_null_and_unknown_languages_are_english`: Missing facts are null and unknown languages are english (2 cases; UT-GEN-001)
- `test_the_default_language_is_english`: The default language is english (UT-GEN-001)
- `test_the_four_fields_are_read_from_any_wrapping`: The four fields are read from any wrapping (6 cases; UT-GEN-002)
- `test_whitespace_inside_each_field_is_collapsed`: Whitespace inside each field is collapsed (UT-GEN-002)
- `test_a_missing_or_empty_field_is_named`: A missing or empty field is named (20 cases; UT-GEN-003)
- `test_a_reply_without_an_object_is_not_json`: A reply without an object is not json (7 cases; UT-GEN-004)
- `test_a_broken_object_is_not_valid_json`: A broken object is not valid json (3 cases; UT-GEN-004)
- `test_length_limits_and_their_messages`: Length limits and their messages (UT-GEN-008)
- `test_basic_copy_in_english_uses_every_fact_and_the_discount`: Basic copy in english uses every fact and the discount (UT-GEN-010)
- `test_basic_copy_in_bangla`: Basic copy in bangla (UT-GEN-010)
- `test_basic_copy_without_some_facts`: Basic copy without some facts (7 cases; UT-GEN-010)
- `test_basic_copy_is_cut_to_the_limits`: Basic copy is cut to the limits (UT-GEN-010)
- `test_the_first_good_reply_wins_with_no_warning`: The first good reply wins with no warning (UT-GEN-005)
- `test_a_failing_provider_is_tried_once_and_named`: A failing provider is tried once and named (UT-GEN-006)
- `test_an_invented_number_is_retried_then_rejected`: An invented number is retried then rejected (UT-GEN-007)
- `test_a_long_reply_counts_its_length_problems`: A long reply counts its length problems (UT-GEN-008)
- `test_no_provider_means_basic_copy_and_a_log_line`: No provider means basic copy and a log line (UT-GEN-009)
- `test_every_provider_failing_keeps_all_warnings_in_order`: Every provider failing keeps all warnings in order (UT-GEN-006, UT-GEN-007)

</details>

#### `backend/tests/unit/test_golden_images.py`

**What it checks:** Every size and template of one fixed ad matches its approved golden picture.

**Tests:** 2 test functions, 21 runs with parameters. **Case IDs:** UT-RND-004.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_golden_images.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_golden_images.py::test_render_matches_its_golden" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_render_matches_its_golden`: Render matches its golden (20 cases; UT-RND-004)
- `test_the_difference_measure`: The difference measure (UT-RND-004)

</details>

#### `backend/tests/unit/test_grounding.py`

**What it checks:** Grounding: AI text may not invent prices, numbers, currencies, contacts or risky claims that the user's facts do not support.

**Tests:** 12 test functions, 12 runs with parameters. **Case IDs:** UT-GRD-001, UT-GRD-009, UT-GRD-002, UT-GRD-003, UT-GRD-007, UT-GRD-004, UT-GRD-006, UT-GRD-005, UT-GRD-011.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_grounding.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_grounding.py::test_numbers_are_compared_by_value" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_numbers_are_compared_by_value`: Numbers are compared by value (UT-GRD-001)
- `test_clean_text_passes`: Clean text passes (UT-GRD-009)
- `test_discount_percent_is_derived_from_prices`: Discount percent is derived from prices (UT-GRD-002)
- `test_invented_price_is_flagged`: Invented price is flagged (UT-GRD-003)
- `test_unit_equivalents_are_allowed`: Unit equivalents are allowed (UT-GRD-002)
- `test_numbers_from_features_are_allowed`: Numbers from features are allowed (UT-GRD-002, UT-GRD-007)
- `test_wrong_currency_is_flagged`: Wrong currency is flagged (UT-GRD-004)
- `test_currency_words_need_word_boundaries`: Currency words need word boundaries (UT-GRD-004)
- `test_risky_claims_need_support_in_user_text`: Risky claims need support in user text (UT-GRD-006, UT-GRD-007)
- `test_contacts_are_flagged`: Contacts are flagged (UT-GRD-005)
- `test_empty_fields_are_ignored`: Empty fields are ignored (UT-GRD-009)
- `test_facts_from_product_object`: Facts from product object (UT-GRD-011)

</details>

#### `backend/tests/unit/test_grounding_cases.py`

**What it checks:** The UT-GRD catalogue cases for grounding, plus the rude-word check.

**Tests:** 18 test functions, 128 runs with parameters. **Case IDs:** UT-GRD-001, UT-GRD-002, UT-GRD-003, UT-GRD-004, UT-GRD-005, UT-GRD-006, UT-GRD-007, UT-GRD-008, UT-GRD-009, UT-GRD-010, UT-GRD-012, REG-030, UT-MOD-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_grounding_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_grounding_cases.py::test_numbers_are_normalised" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_numbers_are_normalised`: Numbers are normalised (UT-GRD-001)
- `test_allowed_numbers_include_the_discount_and_unit_conversions`: Allowed numbers include the discount and unit conversions (UT-GRD-002)
- `test_an_invented_number_is_flagged`: An invented number is flagged (UT-GRD-003)
- `test_a_wrong_currency_is_flagged`: A wrong currency is flagged (UT-GRD-004)
- `test_invented_contacts_are_flagged`: Invented contacts are flagged (UT-GRD-005)
- `test_unsupported_risky_claims_are_flagged`: Unsupported risky claims are flagged (UT-GRD-006)
- `test_a_claim_in_the_facts_is_supported`: A claim in the facts is supported (UT-GRD-007)
- `test_rude_words_are_inappropriate_language`: Rude words are inappropriate language (UT-GRD-008)
- `test_clean_text_has_no_issues`: Clean text has no issues (UT-GRD-009)
- `test_a_contact_in_the_facts_may_be_repeated`: A contact in the facts may be repeated (20 cases; UT-GRD-012)
- `test_a_contact_that_is_not_in_the_facts_is_still_flagged`: A contact that is not in the facts is still flagged (14 cases; UT-GRD-012)
- `test_an_entered_number_with_another_country_code_is_refused`: An entered number with another country code is refused (UT-GRD-012)
- `test_other_forms_of_entered_contacts`: Other forms of entered contacts (UT-GRD-012)
- `test_the_digits_of_a_phone_number_are_no_price`: The digits of a phone number are no price (UT-GRD-012, UT-GRD-003)
- `test_numbers_in_a_row_in_the_facts_stay_numbers`: Numbers in a row in the facts stay numbers (UT-GRD-012, REG-030)
- `test_every_listed_word_is_found_in_any_case`: Every listed word is found in any case (74 cases; UT-MOD-001)

</details>

#### `backend/tests/unit/test_images.py`

**What it checks:** Upload inspection: allowed formats, warnings (small, transparent, CMYK, rotated, animated), rejections (empty, not an image, too big, too many pixels, truncated), and saving by hash.

**Tests:** 19 test functions, 19 runs with parameters. **Case IDs:** UT-IMG-008, UT-IMG-004, UT-IMG-010, UT-IMG-007, UT-IMG-009, UT-IMG-001, UT-IMG-003, UT-IMG-002, UT-IMG-005, UT-IMG-011.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_images.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_images.py::test_good_jpeg_is_accepted_without_warnings" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_good_jpeg_is_accepted_without_warnings`: Good jpeg is accepted without warnings (UT-IMG-008)
- `test_good_png_and_webp_are_accepted`: Good png and webp are accepted (UT-IMG-004)
- `test_low_resolution_warns_but_is_accepted`: Low resolution warns but is accepted (UT-IMG-010)
- `test_min_side_is_configurable_for_logos`: Min side is configurable for logos (UT-IMG-010)
- `test_transparent_png_warns`: Transparent png warns (UT-IMG-010)
- `test_palette_png_with_transparency_warns`: Palette png with transparency warns (UT-IMG-010)
- `test_cmyk_jpeg_warns`: Cmyk jpeg warns (UT-IMG-010)
- `test_extreme_aspect_ratio_warns`: Extreme aspect ratio warns (UT-IMG-007)
- `test_exif_rotation_flag_warns`: Exif rotation flag warns (UT-IMG-009)
- `test_animated_png_warns`: Animated png warns (UT-IMG-010)
- `test_empty_upload_is_rejected`: Empty upload is rejected (UT-IMG-001)
- `test_non_image_is_rejected`: Non image is rejected (UT-IMG-003)
- `test_oversized_upload_is_rejected_before_decoding`: Oversized upload is rejected before decoding (UT-IMG-002)
- `test_unsupported_format_is_rejected`: Unsupported format is rejected (UT-IMG-004)
- `test_too_many_pixels_is_rejected_without_decoding`: Too many pixels is rejected without decoding (UT-IMG-005)
- `test_truncated_file_is_rejected_as_corrupt`: Truncated file is rejected as corrupt (UT-IMG-011)
- `test_save_image_writes_the_original_bytes_under_the_hash_name`: Save image writes the original bytes under the hash name (UT-IMG-008)
- `test_save_image_is_idempotent_and_leaves_no_temp_files`: Save image is idempotent and leaves no temp files (UT-IMG-008)
- `test_different_images_get_different_files`: Different images get different files (UT-IMG-008)

</details>

#### `backend/tests/unit/test_images_cases.py`

**What it checks:** The UT-IMG catalogue cases for upload inspection.

**Tests:** 12 test functions, 21 runs with parameters. **Case IDs:** UT-IMG-001, UT-IMG-002, UT-IMG-003, UT-IMG-004, UT-IMG-005, UT-IMG-006, UT-IMG-007, UT-IMG-008, UT-IMG-009, REG-022.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_images_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_images_cases.py::test_an_empty_upload_is_rejected" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_an_empty_upload_is_rejected`: An empty upload is rejected (UT-IMG-001)
- `test_one_byte_over_the_limit_is_too_large`: One byte over the limit is too large (UT-IMG-002)
- `test_a_file_that_is_not_an_image_is_rejected`: A file that is not an image is rejected (3 cases; UT-IMG-003)
- `test_disallowed_formats_are_rejected`: Disallowed formats are rejected (3 cases; UT-IMG-004)
- `test_allowed_formats_are_accepted`: Allowed formats are accepted (3 cases; UT-IMG-004)
- `test_a_header_claiming_30000_by_30000_is_rejected_before_decoding`: A header claiming 30000 by 30000 is rejected before decoding (UT-IMG-005)
- `test_a_product_photo_below_320_pixels_is_rejected`: A product photo below 320 pixels is rejected (2 cases; UT-IMG-006)
- `test_a_product_photo_below_600_pixels_is_accepted_with_a_warning`: A product photo below 600 pixels is accepted with a warning (3 cases; UT-IMG-006)
- `test_a_logo_below_64_pixels_is_rejected`: A logo below 64 pixels is rejected (UT-IMG-006)
- `test_an_extreme_aspect_is_a_warning_not_a_rejection`: An extreme aspect is a warning not a rejection (UT-IMG-007)
- `test_the_same_bytes_give_the_same_hash_and_are_saved_unchanged`: The same bytes give the same hash and are saved unchanged (UT-IMG-008)
- `test_a_rotated_jpeg_reports_its_displayed_size`: A rotated jpeg reports its displayed size (UT-IMG-009, REG-022)

</details>

#### `backend/tests/unit/test_lint_python.py`

**What it checks:** The Python lint gates are switched on and pass: formatting, Ruff rules with docstrings, strict mypy, and the layer import contracts.

**Tests:** 13 test functions, 13 runs with parameters. **Case IDs:** LINT-PY-001, LINT-PY-002, LINT-PY-003, LINT-PY-004, LINT-PY-006.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_lint_python.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_lint_python.py::test_backend_and_scripts_are_formatted" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_backend_and_scripts_are_formatted`: Backend and scripts are formatted (LINT-PY-001)
- `test_lint_rule_sets_are_enabled_with_google_docstrings`: Lint rule sets are enabled with google docstrings (LINT-PY-002)
- `test_every_ignore_entry_names_a_task`: Every ignore entry names a task (LINT-PY-002)
- `test_backend_and_scripts_pass_the_lint_rules`: Backend and scripts pass the lint rules (LINT-PY-002)
- `test_mypy_is_strict_with_the_pydantic_plugin`: Mypy is strict with the pydantic plugin (LINT-PY-003)
- `test_every_type_ignore_has_an_error_code_and_a_reason`: Every type ignore has an error code and a reason (LINT-PY-003)
- `test_backend_app_passes_strict_mypy`: Backend app passes strict mypy (LINT-PY-003)
- `test_layer_contract_orders_api_services_adapters_domain`: Layer contract orders api services adapters domain (LINT-PY-004)
- `test_domain_is_pure_contract_forbids_frameworks_and_adapters`: Domain is pure contract forbids frameworks and adapters (LINT-PY-004)
- `test_every_ignored_import_names_a_task`: Every ignored import names a task (LINT-PY-004)
- `test_all_import_contracts_are_kept`: All import contracts are kept (LINT-PY-004)
- `test_missing_docstring_rules_are_not_ignored_for_the_app`: Missing docstring rules are not ignored for the app (LINT-PY-006)
- `test_every_public_module_class_and_function_in_the_app_is_documented`: Every public module class and function in the app is documented (LINT-PY-006)

</details>

#### `backend/tests/unit/test_lint_static_cases.py`

**What it checks:** Static gates: no blind excepts, dependency licences, no broken doc links, hashed pins and npm ci, and outbound calls only to fixed allowed hosts (no user-supplied URLs).

**Tests:** 12 test functions, 21 runs with parameters. **Case IDs:** LINT-PY-005, LINT-DEP-017, LINT-DOC-016, SEC-DEP-001, SEC-SSRF-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_lint_static_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_lint_static_cases.py::test_ruff_checks_for_blind_excepts" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_ruff_checks_for_blind_excepts`: Ruff checks for blind excepts (LINT-PY-005)
- `test_every_broad_except_is_on_the_tagged_allow_list`: Every broad except is on the tagged allow list (LINT-PY-005)
- `test_every_dependency_licence_is_allowed_or_reviewed`: Every dependency licence is allowed or reviewed (LINT-DEP-017)
- `test_licence_verdicts`: Licence verdicts (9 cases; LINT-DEP-017)
- `test_docs_have_no_broken_links`: Docs have no broken links (LINT-DOC-016)
- `test_every_python_pin_carries_hashes`: Every python pin carries hashes (2 cases; SEC-DEP-001)
- `test_installs_require_hashes_and_npm_ci`: Installs require hashes and npm ci (SEC-DEP-001)
- `test_lockfiles_are_committed`: Lockfiles are committed (SEC-DEP-001)
- `test_outbound_calls_go_only_to_fixed_allowed_hosts`: Outbound calls go only to fixed allowed hosts (SEC-SSRF-001)
- `test_every_url_literal_names_an_allowed_host`: Every url literal names an allowed host (SEC-SSRF-001)
- `test_no_request_field_takes_a_url_or_redirect`: No request field takes a url or redirect (SEC-SSRF-001)
- `test_the_checker_catches_a_user_controlled_url`: The checker catches a user controlled url (SEC-SSRF-001)

</details>

#### `backend/tests/unit/test_mail.py`

**What it checks:** Sending email: Mailjet, Brevo, the Gmail Apps Script and SMTP, the order they are tried in, and clear errors when each fails.

**Tests:** 14 test functions, 14 runs with parameters. **Case IDs:** IT-MAIL-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_mail.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_mail.py::test_mailjet_gets_a_v31_message_with_basic_auth" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_mailjet_gets_a_v31_message_with_basic_auth`: Mailjet gets a v31 message with basic auth (IT-MAIL-001)
- `test_brevo_is_used_when_only_its_key_is_set`: Brevo is used when only its key is set (IT-MAIL-001)
- `test_mailjet_wins_if_both_are_set`: Mailjet wins if both are set (IT-MAIL-001)
- `test_a_rejected_key_a_server_error_and_a_network_failure_are_clear_mail_errors`: A rejected key a server error and a network failure are clear mail errors (IT-MAIL-001)
- `test_nothing_is_sent_when_email_is_not_set_up`: Nothing is sent when email is not set up (IT-MAIL-001)
- `test_the_gmail_script_gets_the_secret_and_the_message`: The gmail script gets the secret and the message (IT-MAIL-001)
- `test_the_gmail_script_url_must_be_googles_own_address`: The gmail script url must be googles own address (IT-MAIL-001)
- `test_gmail_script_problems_are_clear_mail_errors`: Gmail script problems are clear mail errors (IT-MAIL-001)
- `test_when_one_way_fails_the_next_configured_way_is_tried`: When one way fails the next configured way is tried (IT-MAIL-001)
- `test_when_every_way_fails_the_error_names_each_one`: When every way fails the error names each one (IT-MAIL-001)
- `test_smtp_logs_in_with_starttls_and_sends_from_the_gmail_address`: Smtp logs in with starttls and sends from the gmail address (IT-MAIL-001)
- `test_smtp_on_port_465_uses_tls_from_the_start`: Smtp on port 465 uses tls from the start (IT-MAIL-001)
- `test_smtp_problems_are_clear_mail_errors`: Smtp problems are clear mail errors (IT-MAIL-001)
- `test_the_html_version_travels_with_every_way_of_sending`: The html version travels with every way of sending (IT-MAIL-001)

</details>

#### `backend/tests/unit/test_mail_templates.py`

**What it checks:** The sign-up code email carries the code in every part, shows the drawn logo even when pictures are blocked, and escapes the code in HTML.

**Tests:** 5 test functions, 5 runs with parameters. **Case IDs:** IT-MAIL-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_mail_templates.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_mail_templates.py::test_the_code_email_carries_the_code_in_every_part" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_code_email_carries_the_code_in_every_part`: The code email carries the code in every part (IT-MAIL-001)
- `test_the_logo_shows_even_when_the_mail_app_blocks_pictures`: The logo shows even when the mail app blocks pictures (IT-MAIL-001)
- `test_the_code_is_escaped_in_the_html`: The code is escaped in the html (IT-MAIL-001)
- `test_the_reset_email_has_a_button_the_link_as_text_and_a_plain_version`: The reset email has a button the link as text and a plain version (IT-MAIL-001)
- `test_the_reset_link_cannot_break_out_of_the_html`: The reset link cannot break out of the html (IT-MAIL-001)

</details>

#### `backend/tests/unit/test_model_lists.py`

**What it checks:** At start-up the log says whether each AI service still offers the configured models: a retired model or an unreadable list is a warning without secrets, nobody is asked without a key, and the start does not wait.

**Tests:** 7 test functions. **Case IDs:** REG-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_model_lists.py -v
```

#### `backend/tests/unit/test_moderation.py`

**What it checks:** The rude-word list (English, Banglish, Bangla script, simple disguises) and reading the photo check verdict.

**Tests:** 9 test functions, 9 runs with parameters. **Case IDs:** UT-MOD-001, UT-MOD-002, UT-MOD-003, UT-MOD-004, UT-MOD-005.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_moderation.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_moderation.py::test_plain_rude_words_are_found" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_plain_rude_words_are_found`: Plain rude words are found (UT-MOD-001)
- `test_simple_disguises_are_found`: Simple disguises are found (UT-MOD-001)
- `test_banglish_and_bangla_script_are_found`: Banglish and bangla script are found (UT-MOD-001)
- `test_normal_ad_words_are_not_flagged`: Normal ad words are not flagged (UT-MOD-001)
- `test_nothing_to_check_is_fine`: Nothing to check is fine (UT-MOD-001)
- `test_message_names_the_words`: Message names the words (UT-MOD-002)
- `test_photo_verdict_reads_the_models_json`: Photo verdict reads the models json (UT-MOD-003)
- `test_an_unreadable_verdict_is_never_a_pass`: An unreadable verdict is never a pass (UT-MOD-004)
- `test_no_gemini_key_means_the_check_is_off`: No gemini key means the check is off (UT-MOD-005)

</details>

#### `backend/tests/unit/test_mutation_score.py`

**What it checks:** scripts/mutation_score.py: the 80% mutation gate on the domain code.

**Tests:** 4 test functions, 5 runs with parameters. **Case IDs:** LINT-ALL-023.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_mutation_score.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_mutation_score.py::test_score_counts_timeouts_as_caught_and_ignores_skipped" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_score_counts_timeouts_as_caught_and_ignores_skipped`: Score counts timeouts as caught and ignores skipped (LINT-ALL-023)
- `test_the_gate_is_80_percent`: The gate is 80 percent (2 cases; LINT-ALL-023)
- `test_no_results_fails`: No results fails (LINT-ALL-023)
- `test_mutmut_is_configured_for_the_domain_only`: Mutmut is configured for the domain only (LINT-ALL-023)

</details>

#### `backend/tests/unit/test_normalize.py`

**What it checks:** Price, percent, discount and unit parsing, including Indian grouping, Bangla digits and wrong discount claims.

**Tests:** 21 test functions, 119 runs with parameters. **Case IDs:** UT-NORM-001, UT-NORM-002, UT-NORM-003, UT-NORM-007, UT-NORM-009, UT-NORM-004, UT-NORM-005, UT-NORM-006, UT-NORM-008, UT-NORM-017, UT-NORM-010, UT-NORM-011, UT-NORM-012, UT-NORM-013, UT-NORM-014, UT-NORM-018, UT-NORM-015.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_normalize.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_normalize.py::test_parse_price_exact" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_parse_price_exact`: Parse price exact (22 cases; UT-NORM-001, UT-NORM-002, UT-NORM-003)
- `test_parse_price_qualifiers_are_not_exact`: Parse price qualifiers are not exact (6 cases; UT-NORM-007)
- `test_parse_price_numbers`: Parse price numbers (4 cases; UT-NORM-009)
- `test_parse_price_rejects_unreadable_or_ambiguous`: Parse price rejects unreadable or ambiguous (18 cases; UT-NORM-004, UT-NORM-005, UT-NORM-006, UT-NORM-008)
- `test_decimal_comma_error_explains_the_fix`: Decimal comma error explains the fix (UT-NORM-004)
- `test_errors_are_value_errors`: Errors are value errors (UT-NORM-017)
- `test_equivalent_formats_give_the_same_amount`: Equivalent formats give the same amount (UT-NORM-002, UT-NORM-003)
- `test_parse_percent`: Parse percent (7 cases; UT-NORM-010)
- `test_parse_percent_rejects`: Parse percent rejects (8 cases; UT-NORM-011)
- `test_discount_matching_claim_is_consistent`: Discount matching claim is consistent (UT-NORM-012)
- `test_discount_rounding_within_tolerance`: Discount rounding within tolerance (UT-NORM-012)
- `test_discount_wrong_claim_is_flagged`: Discount wrong claim is flagged (UT-NORM-012)
- `test_discount_without_claim_just_reports_percent`: Discount without claim just reports percent (UT-NORM-012)
- `test_sale_price_above_original_is_inconsistent`: Sale price above original is inconsistent (UT-NORM-013)
- `test_no_discount_but_claimed_is_flagged`: No discount but claimed is flagged (UT-NORM-012)
- `test_zero_original_price_is_inconsistent`: Zero original price is inconsistent (UT-NORM-013)
- `test_equivalent_units_are_equal`: Equivalent units are equal (11 cases; UT-NORM-014)
- `test_different_units_are_not_equal`: Different units are not equal (5 cases; UT-NORM-014)
- `test_canonical_unit_text`: Canonical unit text (12 cases; UT-NORM-018)
- `test_parse_unit_rejects`: Parse unit rejects (15 cases; UT-NORM-015)
- `test_unparseable_unit_raises_instead_of_returning_false`: Unparseable unit raises instead of returning false (UT-NORM-015)

</details>

#### `backend/tests/unit/test_normalize_cases.py`

**What it checks:** The UT-NORM catalogue cases for price, percent, discount and unit parsing.

**Tests:** 16 test functions, 29 runs with parameters. **Case IDs:** UT-NORM-001, UT-NORM-002, UT-NORM-003, UT-NORM-004, UT-NORM-005, UT-NORM-006, UT-NORM-007, UT-NORM-008, UT-NORM-009, UT-NORM-010, UT-NORM-011, UT-NORM-012, UT-NORM-013, UT-NORM-014, UT-NORM-015, UT-NORM-016.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_normalize_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_normalize_cases.py::test_a_plain_number_is_an_exact_price_without_currency" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_plain_number_is_an_exact_price_without_currency`: A plain number is an exact price without currency (UT-NORM-001)
- `test_thousands_separator_and_taka_sign`: Thousands separator and taka sign (UT-NORM-002)
- `test_code_prefix_and_bangla_digits`: Code prefix and bangla digits (2 cases; UT-NORM-003)
- `test_a_decimal_comma_is_ambiguous_and_the_error_shows_the_fix`: A decimal comma is ambiguous and the error shows the fix (UT-NORM-004)
- `test_more_than_two_decimals_is_refused`: More than two decimals is refused (2 cases; UT-NORM-005)
- `test_two_currencies_are_refused`: Two currencies are refused (UT-NORM-006)
- `test_qualifiers_make_a_price_not_exact`: Qualifiers make a price not exact (2 cases; UT-NORM-007)
- `test_each_invalid_type_or_value_has_its_own_message`: Each invalid type or value has its own message (UT-NORM-008)
- `test_float_noise_is_removed`: Float noise is removed (UT-NORM-009)
- `test_percent_forms`: Percent forms (5 cases; UT-NORM-010)
- `test_percent_bounds`: Percent bounds (4 cases; UT-NORM-011)
- `test_discount_consistency_within_one_point`: Discount consistency within one point (UT-NORM-012)
- `test_invalid_discounts`: Invalid discounts (2 cases; UT-NORM-013)
- `test_units_equal`: Units equal (3 cases; UT-NORM-014)
- `test_an_unparseable_unit_raises`: An unparseable unit raises (UT-NORM-015)
- `test_a_formatted_price_parses_back_to_the_same_amount`: A formatted price parses back to the same amount (UT-NORM-016)

</details>

#### `backend/tests/unit/test_one_time_codes.py`

**What it checks:** Emailed codes and links: 6 digits, only the hash is kept, 10-minute expiry, lockout after 5 wrong tries, single-use 30-minute links, resend limits.

**Tests:** 6 test functions, 6 runs with parameters. **Case IDs:** UT-EMAIL-011, UT-EMAIL-012, SEC-EMAIL-001, SEC-EMAIL-003.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_one_time_codes.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_one_time_codes.py::test_codes_are_six_digits_with_a_uniform_first_digit" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_codes_are_six_digits_with_a_uniform_first_digit`: Codes are six digits with a uniform first digit (UT-EMAIL-011)
- `test_only_the_hash_is_kept`: Only the hash is kept (UT-EMAIL-011)
- `test_code_expires_after_ten_minutes`: Code expires after ten minutes (UT-EMAIL-012)
- `test_fifth_wrong_attempt_locks_and_sixth_is_refused_even_when_right`: Fifth wrong attempt locks and sixth is refused even when right (UT-EMAIL-012, SEC-EMAIL-001)
- `test_link_is_single_use_and_expires_after_thirty_minutes`: Link is single use and expires after thirty minutes (UT-EMAIL-012, SEC-EMAIL-003)
- `test_resend_waits_a_minute_and_stops_after_five_a_day`: Resend waits a minute and stops after five a day (SEC-EMAIL-001)

</details>

#### `backend/tests/unit/test_palette.py`

**What it checks:** The palette engine: colour maths against published values, readable colours from any swatches (property-based), and how an occasion blends with a brand.

**Tests:** 18 test functions, 27 runs with parameters. **Case IDs:** none yet (proposed: UT-PAL-001..005).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_palette.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_palette.py::test_contrast_is_the_one_of_wcag" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_contrast_is_the_one_of_wcag`: Contrast is the one of wcag (4 cases)
- `test_oklch_has_the_known_values`: Oklch has the known values (3 cases)
- `test_a_colour_survives_the_way_there_and_back`: A colour survives the way there and back
- `test_a_colour_no_screen_can_show_loses_chroma_and_keeps_its_hue`: A colour no screen can show loses chroma and keeps its hue
- `test_every_pair_is_readable_whatever_the_swatches`: Every pair is readable whatever the swatches
- `test_every_grey_alone_gives_a_readable_palette`: Every grey alone gives a readable palette
- `test_the_whole_playbook_gives_readable_palettes`: The whole playbook gives readable palettes
- `test_swatches_that_are_readable_already_are_used_as_they_are`: Swatches that are readable already are used as they are
- `test_one_strong_colour_becomes_the_accent_on_a_light_tint`: One strong colour becomes the accent on a light tint
- `test_an_accent_that_is_too_close_changes_its_lightness_and_not_its_hue`: An accent that is too close changes its lightness and not its hue
- `test_an_occasion_gives_the_ground_and_shares_the_accent_with_the_brand`: An occasion gives the ground and shares the accent with the brand
- `test_the_share_of_the_occasion_is_the_one_of_the_rules`: The share of the occasion is the one of the rules
- `test_a_brand_never_turns_an_occasion_into_a_strange_colour`: A brand never turns an occasion into a strange colour
- `test_a_grey_has_no_hue_to_blend`: A grey has no hue to blend
- `test_capitals_and_repeated_swatches_change_nothing`: Capitals and repeated swatches change nothing
- `test_wrong_swatches_are_refused`: Wrong swatches are refused (5 cases)
- `test_a_contrast_that_some_colours_cannot_reach_is_refused`: A contrast that some colours cannot reach is refused
- `test_a_palette_has_the_five_roles`: A palette has the five roles

</details>

#### `backend/tests/unit/test_planner.py`

**What it checks:** The planner without a database: which choices fit a brief, what the AI is asked, which replies are refused, and the rules that plan without an AI.

**Tests:** 21 test functions. **Case IDs:** none yet (proposed: UT-PLAN-001..010).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_planner.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_planner.py::test_every_brief_has_at_least_three_layouts_and_every_one_suits_its_goal" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_brief_has_at_least_three_layouts_and_every_one_suits_its_goal`: Every brief has at least three layouts and every one suits its goal
- `test_what_the_brand_decided_is_not_a_choice_any_more`: What the brand decided is not a choice any more
- `test_an_own_audience_gets_the_looks_of_the_nearest_group`: An own audience gets the looks of the nearest group
- `test_an_own_audience_keeps_its_own_reading_level`: An own audience keeps its own reading level
- `test_the_prompt_has_the_facts_and_only_the_fitting_part_of_the_playbook`: The prompt has the facts and only the fitting part of the playbook
- `test_the_prompt_never_has_contacts`: The prompt never has contacts
- `test_a_good_reply_becomes_a_design_with_colours_from_code`: A good reply becomes a design with colours from code
- `test_the_brands_words_are_in_the_text_and_an_occasion_changes_the_colours`: The brands words are in the text and an occasion changes the colours
- `test_a_reason_with_an_invented_number_is_replaced_and_the_plan_stays`: A reason with an invented number is replaced and the plan stays
- `test_a_background_nobody_can_use_is_replaced`: A background nobody can use is replaced
- `test_a_wrong_reply_is_sent_back_once_with_the_reason`: A wrong reply is sent back once with the reason
- `test_two_variants_are_not_enough`: Two variants are not enough
- `test_after_two_bad_replies_the_next_service_is_asked_and_then_the_rules`: After two bad replies the next service is asked and then the rules
- `test_the_words_of_the_offer_are_facts`: The words of the offer are facts
- `test_the_rules_plan_three_grounded_variants_the_same_way_each_time`: The rules plan three grounded variants the same way each time
- `test_the_rules_keep_to_long_names_and_forbidden_words`: The rules keep to long names and forbidden words
- `test_the_badge_comes_from_the_facts`: The badge comes from the facts
- `test_reasons_are_in_the_language_of_the_person`: Reasons are in the language of the person
- `test_a_check_that_refuses_a_reply_counts_like_a_wrong_shape`: A check that refuses a reply counts like a wrong shape
- `test_the_last_day_of_an_offer_is_a_fact`: The last day of an offer is a fact
- `test_a_dash_between_words_is_not_counted_as_one`: A dash between words is not counted as one

</details>

#### `backend/tests/unit/test_playbook.py`

**What it checks:** The playbook: the shipped file fits its schema, every reference in it leads somewhere, the 32 layouts are usable, a recorded version never changes, and the app does not start with a broken one.

**Tests:** 13 test functions, 33 runs with parameters. **Case IDs:** none yet (proposed: UT-PLAY-001..007).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_playbook.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_playbook.py::test_every_version_fits_the_json_schema" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_version_fits_the_json_schema`: Every version fits the json schema
- `test_the_schema_file_is_the_one_of_the_models`: The schema file is the one of the models
- `test_a_version_never_changes_once_it_is_recorded`: A version never changes once it is recorded
- `test_it_has_the_content_of_the_plan`: It has the content of the plan
- `test_every_goal_leaves_a_choice_of_three_archetypes_that_suit_it`: Every goal leaves a choice of three archetypes that suit it
- `test_the_words_pass_our_own_checks_without_any_facts`: The words pass our own checks without any facts
- `test_no_two_pieces_of_a_layout_cover_each_other`: No two pieces of a layout cover each other
- `test_every_text_has_room_for_a_line_and_the_photo_is_large`: Every text has room for a line and the photo is large
- `test_a_broken_playbook_is_refused_and_the_message_names_the_mistake`: A broken playbook is refused and the message names the mistake (21 cases)
- `test_the_number_in_the_file_is_the_one_in_its_name`: The number in the file is the one in its name
- `test_an_unknown_version_is_refused`: An unknown version is refused
- `test_it_is_read_once`: It is read once
- `test_the_app_does_not_start_with_a_broken_playbook`: The app does not start with a broken playbook

</details>

#### `backend/tests/unit/test_production_settings.py`

**What it checks:** Unsafe production settings stop the app; development is never blocked.

**Tests:** 3 test functions, 6 runs with parameters. **Case IDs:** SEC-CFG-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_production_settings.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_production_settings.py::test_development_is_never_blocked" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_development_is_never_blocked`: Development is never blocked (SEC-CFG-001)
- `test_a_correct_production_setup_passes`: A correct production setup passes (SEC-CFG-001)
- `test_unsafe_production_values_stop_the_app`: Unsafe production values stop the app (4 cases; SEC-CFG-001)

</details>

#### `backend/tests/unit/test_profile_checks.py`

**What it checks:** Product and brand readiness: what blocks text generation or drawing, warnings, and prompt-injection phrases in the user's text.

**Tests:** 14 test functions, 28 runs with parameters. **Case IDs:** UT-PROF-001, UT-PROF-003, UT-PROF-002, UT-PROF-004.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_profile_checks.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_profile_checks.py::test_complete_profile_has_no_issues" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_complete_profile_has_no_issues`: Complete profile has no issues (UT-PROF-001)
- `test_problems_that_block_generation`: Problems that block generation (5 cases; UT-PROF-001)
- `test_missing_image_blocks_rendering_but_not_text_generation`: Missing image blocks rendering but not text generation (UT-PROF-001)
- `test_no_discount_is_a_warning_not_a_block`: No discount is a warning not a block (UT-PROF-003)
- `test_missing_optional_data_gives_non_blocking_notes`: Missing optional data gives non blocking notes (UT-PROF-003)
- `test_missing_key_features_is_a_warning`: Missing key features is a warning (UT-PROF-003)
- `test_prompt_injection_in_key_features_is_detected`: Prompt injection in key features is detected (UT-PROF-002)
- `test_incomplete_brand`: Incomplete brand (UT-PROF-003)
- `test_archived_or_missing_brand_blocks_generation`: Archived or missing brand blocks generation (UT-PROF-001)
- `test_long_description_warns`: Long description warns (UT-PROF-003)
- `test_prompt_injection_is_detected`: Prompt injection is detected (7 cases; UT-PROF-002)
- `test_normal_text_is_not_flagged`: Normal text is not flagged (5 cases; UT-PROF-002)
- `test_injection_in_claims_and_name_is_found`: Injection in claims and name is found (UT-PROF-002)
- `test_unknown_stage_is_an_error`: Unknown stage is an error (UT-PROF-004)

</details>

#### `backend/tests/unit/test_profile_checks_contract.py`

**What it checks:** The full readiness contract the page shows: code, field, message, severity and what each issue blocks.

**Tests:** 11 test functions, 44 runs with parameters. **Case IDs:** UT-PROF-001, UT-PROF-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_profile_checks_contract.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_profile_checks_contract.py::test_a_complete_product_with_a_complete_brand_has_no_issue" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_complete_product_with_a_complete_brand_has_no_issue`: A complete product with a complete brand has no issue (UT-PROF-001)
- `test_an_empty_product_reports_every_issue_in_order`: An empty product reports every issue in order (3 cases; UT-PROF-001)
- `test_a_product_without_key_features_attribute_is_treated_as_having_none`: A product without key features attribute is treated as having none (UT-PROF-001)
- `test_price_rules`: Price rules (8 cases; UT-PROF-001)
- `test_description_length_limit_is_exclusive`: Description length limit is exclusive (UT-PROF-001)
- `test_brand_rules`: Brand rules (5 cases; UT-PROF-001)
- `test_each_text_field_with_an_instruction_gets_its_own_warning`: Each text field with an instruction gets its own warning (UT-PROF-002)
- `test_the_suspicious_phrase_is_returned_exactly`: The suspicious phrase is returned exactly (12 cases; UT-PROF-002)
- `test_ordinary_text_is_not_flagged`: Ordinary text is not flagged (6 cases; UT-PROF-002)
- `test_what_each_issue_blocks`: What each issue blocks (5 cases; UT-PROF-001)
- `test_an_unknown_stage_is_an_error`: An unknown stage is an error (UT-PROF-001)

</details>

#### `backend/tests/unit/test_render.py`

**What it checks:** The ad renderer: sizes, colours, photo placement and crop, long headlines, repeatable output, backgrounds and layouts.

**Tests:** 20 test functions, 27 runs with parameters. **Case IDs:** UT-RND-007, UT-RND-008, UT-RND-009, UT-RND-010, UT-RND-001, UT-RND-011, UT-RND-013, UT-RND-014, UT-RND-015, UT-RND-002, UT-RND-003, UT-RND-016, REG-045.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_render.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_render.py::test_each_size_has_the_right_dimensions" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_each_size_has_the_right_dimensions`: Each size has the right dimensions (4 cases; UT-RND-007)
- `test_template_background_color`: Template background color (5 cases; UT-RND-008)
- `test_the_photo_is_placed_in_its_box_and_not_changed`: The photo is placed in its box and not changed (UT-RND-009)
- `test_no_photo_draws_a_placeholder`: No photo draws a placeholder (UT-RND-010)
- `test_a_broken_photo_does_not_stop_the_ad`: A broken photo does not stop the ad (UT-RND-010)
- `test_a_very_long_headline_stays_inside_the_picture`: A very long headline stays inside the picture (UT-RND-001)
- `test_same_input_gives_the_same_bytes`: Same input gives the same bytes (UT-RND-011)
- `test_unknown_size_or_template_is_refused`: Unknown size or template is refused (UT-RND-013)
- `test_the_crop_keeps_the_busy_part_of_the_photo`: The crop keeps the busy part of the photo (UT-RND-014)
- `test_a_photo_that_already_fits_is_not_shifted`: A photo that already fits is not shifted (UT-RND-014)
- `test_a_background_image_shows_behind_the_ad_and_the_words_get_a_panel`: A background image shows behind the ad and the words get a panel (UT-RND-015)
- `test_no_background_keeps_the_plain_template_colour`: No background keeps the plain template colour (UT-RND-008)
- `test_a_layout_changes_the_picture_and_a_bad_one_changes_nothing`: A layout changes the picture and a bad one changes nothing (UT-RND-002)
- `test_every_piece_can_be_hidden_without_breaking_the_picture`: Every piece can be hidden without breaking the picture (UT-RND-003)
- `test_the_photo_can_fill_the_whole_ad`: The photo can fill the whole ad (UT-RND-014)
- `test_the_brand_logo_is_drawn_and_without_one_no_tag_is_drawn`: The brand logo is drawn and without one no tag is drawn (UT-RND-016)
- `test_the_user_can_choose_which_part_of_the_photo_shows`: The user can choose which part of the photo shows (UT-RND-014)
- `test_a_very_large_jpeg_is_still_cut_to_the_box_size`: A very large jpeg is still cut to the box size (UT-RND-014)
- `test_the_user_can_colour_the_badge_the_button_and_the_ad`: The user can colour the badge the button and the ad (UT-RND-008)
- `test_a_hidden_added_text_is_not_drawn`: A hidden added text is not drawn (REG-045)

</details>

#### `backend/tests/unit/test_render_preview.py`

**What it checks:** A preview is the finished picture made smaller: compared with every golden picture, with long words and moved pieces.

**Tests:** 4 test functions. **Case IDs:** UT-RND-017.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_render_preview.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_render_preview.py::test_a_preview_is_its_golden_picture_made_smaller" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_preview_is_its_golden_picture_made_smaller`: A preview is its golden picture made smaller (UT-RND-017)
- `test_shortened_words_and_moved_pieces_are_the_same_in_the_preview`: Shortened words and moved pieces are the same in the preview (UT-RND-017)
- `test_no_side_of_a_preview_is_longer_than_the_limit`: No side of a preview is longer than the limit (UT-RND-017)
- `test_a_limit_above_the_real_size_does_not_enlarge_the_picture`: A limit above the real size does not enlarge the picture (UT-RND-017)

</details>

#### `backend/tests/unit/test_render_spec.py`

**What it checks:** The render spec equals the renderer's own sizes, slots, colours, limits, fonts and backgrounds, and its version follows its content.

**Tests:** 7 test functions. **Case IDs:** UT-RND-018.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_render_spec.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_render_spec.py::test_sizes_and_colour_sets_are_the_renderers_own" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_sizes_and_colour_sets_are_the_renderers_own`: Sizes and colour sets are the renderers own (UT-RND-018)
- `test_every_slot_is_where_the_renderer_puts_the_piece`: Every slot is where the renderer puts the piece (UT-RND-018)
- `test_the_limits_are_where_the_renderer_stops`: The limits are where the renderer stops (UT-RND-018)
- `test_the_fonts_say_which_languages_they_can_draw`: The fonts say which languages they can draw (UT-RND-018)
- `test_the_version_follows_the_content`: The version follows the content (UT-RND-018)
- `test_every_background_has_a_small_picture`: Every background has a small picture (UT-RND-018)
- `test_a_background_that_is_not_listed_is_not_found`: A background that is not listed is not found (UT-RND-018)

</details>

#### `backend/tests/unit/test_render_cases.py`

**What it checks:** The UT-RND catalogue cases: long headlines fit or shorten, layouts are clamped, a hidden price is not drawn, a word wider than its box is broken.

**Tests:** 4 test functions, 5 runs with parameters. **Case IDs:** UT-RND-001, UT-RND-002, UT-RND-003, REG-043.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_render_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_render_cases.py::test_a_long_headline_fits_its_box_or_is_shortened_at_the_size_floor" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_long_headline_fits_its_box_or_is_shortened_at_the_size_floor`: A long headline fits its box or is shortened at the size floor (UT-RND-001)
- `test_the_layout_is_clamped_and_bad_values_ignored`: The layout is clamped and bad values ignored (UT-RND-002)
- `test_a_hidden_price_is_not_drawn`: A hidden price is not drawn (UT-RND-003)
- `test_a_word_wider_than_its_box_gets_smaller_and_is_then_broken`: A word wider than its box gets smaller and is then broken (2 cases; REG-043)

</details>

#### `backend/tests/unit/test_response_times.py`

**What it checks:** Times in API answers always carry a UTC offset.

**Tests:** 2 test functions, 8 runs with parameters. **Case IDs:** REG-009.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_response_times.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_response_times.py::test_a_naive_time_from_sqlite_is_sent_as_utc" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_naive_time_from_sqlite_is_sent_as_utc`: A naive time from sqlite is sent as utc (7 cases; REG-009)
- `test_an_aware_time_keeps_its_instant`: An aware time keeps its instant (REG-009)

</details>

#### `backend/tests/unit/test_runtime_lock.py`

**What it checks:** backend/requirements.txt pins every third-party package the app imports.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** REG-018, REG-029, SEC-LOG-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_runtime_lock.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_runtime_lock.py::test_runtime_lock_pins_every_package_the_app_imports" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_runtime_lock_pins_every_package_the_app_imports`: Runtime lock pins every package the app imports (REG-018)

</details>

#### `backend/tests/unit/test_schemas.py`

**What it checks:** Request schemas: colour and price normalisation, currency rules, limits, unknown fields refused, and partial updates.

**Tests:** 30 test functions, 48 runs with parameters. **Case IDs:** UT-SCH-001, UT-SCH-002, SEC-AUTHZ-003, UT-SCH-005, UT-SCH-003, API-PROD-002, UT-SCH-004, UT-SCH-006, REG-015.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_schemas.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_schemas.py::test_hex_colors_are_normalized" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_hex_colors_are_normalized`: Hex colors are normalized (4 cases; UT-SCH-001)
- `test_bad_hex_colors_are_rejected`: Bad hex colors are rejected (6 cases; UT-SCH-001)
- `test_brand_create_cleans_input`: Brand create cleans input (UT-SCH-002)
- `test_brand_requires_a_real_name`: Brand requires a real name (UT-SCH-002)
- `test_brand_rejects_bad_color_and_unknown_fields`: Brand rejects bad color and unknown fields (SEC-AUTHZ-003)
- `test_brand_update_only_contains_sent_fields`: Brand update only contains sent fields (UT-SCH-005)
- `test_brand_limits`: Brand limits (UT-SCH-002)
- `test_price_text_is_normalized_and_currency_detected`: Price text is normalized and currency detected (UT-SCH-003)
- `test_currency_symbol_sets_currency`: Currency symbol sets currency (UT-SCH-003)
- `test_default_currency_is_bdt_when_nothing_says_otherwise`: Default currency is bdt when nothing says otherwise (UT-SCH-003)
- `test_explicit_currency_is_used_for_a_plain_number`: Explicit currency is used for a plain number (UT-SCH-003)
- `test_currency_conflicts_are_rejected`: Currency conflicts are rejected (UT-SCH-003)
- `test_unsupported_currency_is_rejected`: Unsupported currency is rejected (API-PROD-002)
- `test_inexact_prices_cannot_be_stored`: Inexact prices cannot be stored (3 cases; UT-SCH-003)
- `test_bad_prices_are_rejected`: Bad prices are rejected (7 cases; API-PROD-002)
- `test_price_can_be_left_out_so_incomplete_profiles_can_be_saved`: Price can be left out so incomplete profiles can be saved (UT-SCH-004)
- `test_bad_unit_is_rejected_with_a_helpful_message`: Bad unit is rejected with a helpful message (UT-SCH-004)
- `test_blank_unit_becomes_none`: Blank unit becomes none (UT-SCH-004)
- `test_claims_are_cleaned`: Claims are cleaned (UT-SCH-004)
- `test_key_features_are_cleaned_and_limited`: Key features are cleaned and limited (UT-SCH-004)
- `test_generate_request_accepts_only_known_languages`: Generate request accepts only known languages (UT-SCH-006)
- `test_name_and_description_are_trimmed`: Name and description are trimmed (UT-SCH-004)
- `test_product_requires_brand_and_name_and_forbids_unknown_fields`: Product requires brand and name and forbids unknown fields (API-PROD-002, SEC-AUTHZ-003)
- `test_specs_limits`: Specs limits (UT-SCH-004)
- `test_product_update_only_contains_sent_fields`: Product update only contains sent fields (UT-SCH-005)
- `test_product_update_price_with_symbol_also_sets_currency`: Product update price with symbol also sets currency (UT-SCH-005)
- `test_product_update_plain_price_leaves_currency_alone`: Product update plain price leaves currency alone (UT-SCH-005)
- `test_product_update_can_clear_price_but_not_name_or_currency`: Product update can clear price but not name or currency (UT-SCH-005)
- `test_product_update_cannot_move_a_product_to_another_brand`: Product update cannot move a product to another brand (SEC-AUTHZ-003)
- `test_a_currency_that_is_not_text_is_a_validation_error`: A currency that is not text is a validation error (3 cases; REG-015)

</details>

#### `backend/tests/api/test_api_ad_gallery.py`

**What it checks:** Ads by status and the picture of an earlier version.

**Tests:** 8 test functions. **Case IDs:** API-AD-009, IT-DB-007, API-AD-013, SEC-AUTHZ-001, API-APPR-003, API-APPR-005, IT-STOR-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_ad_gallery.py -v
```

<details><summary>Every test in this file</summary>

- test_each_status_lists_its_own_ads
- test_an_edit_moves_an_approved_ad_to_the_drafts
- test_the_ads_of_one_status_come_in_pages
- test_an_unknown_status_is_refused
- test_a_status_shows_only_your_own_ads
- test_an_earlier_version_keeps_its_picture
- test_a_version_or_picture_that_is_not_there_is_a_404
- test_with_a_bucket_the_picture_is_a_short_lived_address

</details>

#### `backend/tests/unit/test_sentences.py`

**What it checks:** Every sentence of the server has a code and values, and the list for the web app is complete.

**Tests:** 10 test functions. **Case IDs:** none yet (proposed: UT-MSG-001, UT-MSG-002).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_sentences.py -v
```

<details><summary>Every test in this file</summary>

- `test_a_sentence_is_plain_text_that_knows_its_code_and_values`: A sentence is plain text that knows its code and values
- `test_it_survives_an_exception_a_copy_and_a_sentence_around_it`: It survives an exception a copy and a sentence around it
- `test_values_can_be_stored_as_json`: Values can be stored as json
- `test_a_wrong_code_or_value_is_a_mistake_in_the_code`: A wrong code or value is a mistake in the code
- `test_an_error_gives_the_words_of_its_sentence`: An error gives the words of its sentence
- `test_every_finding_of_a_rule_is_listed`: Every finding of a rule is listed
- `test_the_list_for_the_web_app_is_up_to_date`: The list for the web app is up to date
- `test_every_use_names_a_sentence_and_its_values`: Every use names a sentence and its values
- `test_every_sentence_is_used`: Every sentence is used
- `test_templates_have_named_values_only`: Templates have named values only

</details>

#### `backend/tests/unit/test_security.py`

**What it checks:** Password hashing, token hashing, email helpers and password rules.

**Tests:** 5 test functions, 5 runs with parameters. **Case IDs:** UT-AUTH-001, UT-AUTH-002, UT-AUTH-004, UT-AUTH-005, UT-EMAIL-001, UT-EMAIL-002, UT-AUTH-003.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_security.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_security.py::test_hash_roundtrip_and_salt" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_hash_roundtrip_and_salt`: Hash roundtrip and salt (UT-AUTH-001, UT-AUTH-002)
- `test_verify_rejects_garbage_hash`: Verify rejects garbage hash (UT-AUTH-002)
- `test_token_hash_is_stable_and_not_the_token`: Token hash is stable and not the token (UT-AUTH-004, UT-AUTH-005)
- `test_email_helpers`: Email helpers (UT-EMAIL-001, UT-EMAIL-002)
- `test_password_rules`: Password rules (UT-AUTH-003)

</details>

#### `backend/tests/unit/test_security_cases.py`

**What it checks:** The UT-AUTH catalogue cases: salted scrypt hashes, the password policy, session tokens and constant-time comparisons.

**Tests:** 6 test functions, 8 runs with parameters. **Case IDs:** UT-AUTH-001, UT-AUTH-002, UT-AUTH-003, UT-AUTH-004, UT-AUTH-005, UT-AUTH-006.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_security_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_security_cases.py::test_a_password_hash_is_salted_scrypt" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_password_hash_is_salted_scrypt`: A password hash is salted scrypt (UT-AUTH-001)
- `test_verify_never_raises`: Verify never raises (3 cases; UT-AUTH-002)
- `test_the_password_policy_names_each_problem`: The password policy names each problem (UT-AUTH-003)
- `test_session_tokens_are_unique_long_and_url_safe`: Session tokens are unique long and url safe (UT-AUTH-004)
- `test_a_token_hash_is_64_hex_and_deterministic`: A token hash is 64 hex and deterministic (UT-AUTH-005)
- `test_secret_comparisons_are_constant_time`: Secret comparisons are constant time (UT-AUTH-006)

</details>

#### `backend/tests/unit/test_smoke_test_output.py`

**What it checks:** scripts/smoke_test.py can print Bangla text even when the terminal cannot show it.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** REG-008.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_smoke_test_output.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_smoke_test_output.py::test_bangla_check_names_print_when_output_is_cp1252" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_bangla_check_names_print_when_output_is_cp1252`: Bangla check names print when output is cp1252 (REG-008)

</details>

#### `backend/tests/unit/test_storage.py`

**What it checks:** Every storage backend (local folder and S3) behaves the same: put, get, delete, unsafe keys refused, production needs a bucket.

**Tests:** 8 test functions, 21 runs with parameters. **Case IDs:** IT-STOR-001, IT-STOR-003, SEC-INJ-005, UT-CFG-001, SEC-CFG-001, API-HEALTH-001, IT-STOR-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_storage.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_storage.py::test_put_then_get_returns_the_same_bytes" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_put_then_get_returns_the_same_bytes`: Put then get returns the same bytes (3 cases; IT-STOR-001)
- `test_missing_key_is_absent_not_an_error`: Missing key is absent not an error (3 cases; IT-STOR-001)
- `test_delete_removes_and_is_repeatable`: Delete removes and is repeatable (3 cases; IT-STOR-001)
- `test_local_storage_leaves_no_temp_files`: Local storage leaves no temp files (IT-STOR-003)
- `test_unsafe_keys_are_refused`: Unsafe keys are refused (6 cases; SEC-INJ-005)
- `test_putting_the_same_key_again_replaces_the_bytes`: Putting the same key again replaces the bytes (3 cases; IT-STOR-001)
- `test_settings_choose_the_backend`: Settings choose the backend (UT-CFG-001)
- `test_production_requires_a_bucket`: Production requires a bucket (SEC-CFG-001)

</details>

#### `backend/tests/unit/test_storage_cases.py`

**What it checks:** Unsafe storage keys (paths that try to escape) are refused.

**Tests:** 1 test functions, 4 runs with parameters. **Case IDs:** SEC-INJ-005.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_storage_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_storage_cases.py::test_unsafe_storage_keys_are_rejected" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_unsafe_storage_keys_are_rejected`: Unsafe storage keys are rejected (4 cases; SEC-INJ-005)

</details>

#### `backend/tests/unit/test_test_infrastructure.py`

**What it checks:** The test tools: model factories, frozen clock, scripted AI, fake DNS, no outside network, and the same random seed every run.

**Tests:** 12 test functions, 20 runs with parameters. **Case IDs:** UT-INFRA-001, REG-037, UT-INFRA-003, UT-INFRA-004, UT-INFRA-006, UT-INFRA-008, REG-017.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_test_infrastructure.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_test_infrastructure.py::test_there_is_a_factory_for_every_model" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_there_is_a_factory_for_every_model`: There is a factory for every model (UT-INFRA-001)
- `test_the_same_seed_builds_the_same_values`: The same seed builds the same values (9 cases; UT-INFRA-001)
- `test_built_values_fit_the_columns`: Built values fit the columns (UT-INFRA-001)
- `test_one_of_each_model_persists_and_passes_the_constraints`: One of each model persists and passes the constraints (UT-INFRA-001)
- `test_clock_freezes_and_shifts_time_exactly`: Clock freezes and shifts time exactly (UT-INFRA-003)
- `test_scripted_ai_replies_in_order_and_records_prompts`: Scripted ai replies in order and records prompts (UT-INFRA-004)
- `test_fake_dns_answers_as_configured`: Fake dns answers as configured (UT-INFRA-006)
- `test_backend_tests_cannot_reach_the_outside_network`: Backend tests cannot reach the outside network (UT-INFRA-008)
- `test_this_machine_is_still_reachable`: This machine is still reachable (UT-INFRA-008)
- `test_random_is_seeded_the_same_way_in_every_run`: Random is seeded the same way in every run (UT-INFRA-008)
- `test_each_test_starts_from_the_same_seed`: Each test starts from the same seed (UT-INFRA-008)
- `test_dev_lock_pins_greenlet_for_the_sqlalchemy_factories`: Dev lock pins greenlet for the sqlalchemy factories (REG-017, UT-INFRA-001)

</details>

#### `backend/tests/unit/test_task_ledger.py`

**What it checks:** The numbers from P5 on are the order of the work: no open task needs a later phase, a row below it, its own phase, or a skipped or unknown task, and each open task is described in its phase file. Each proposed test case has a free ID.

**Tests:** 5 test functions. **Case IDs:** LINT-ALL-028.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_task_ledger.py -v
```

#### `backend/tests/unit/test_traceability.py`

**What it checks:** scripts/traceability.py: due cases need tests, tests need known case ids, the baseline only shrinks, and --tc picks tests by case id.

**Tests:** 14 test functions, 14 runs with parameters. **Case IDs:** LINT-ALL-018.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_traceability.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_traceability.py::test_green_project_passes_and_writes_matrix_and_summary_line" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_green_project_passes_and_writes_matrix_and_summary_line`: Green project passes and writes matrix and summary line (LINT-ALL-018)
- `test_due_case_without_test_fails_naming_the_case`: Due case without test fails naming the case (LINT-ALL-018)
- `test_fixed_regression_row_is_due_and_open_one_is_not`: Fixed regression row is due and open one is not (LINT-ALL-018)
- `test_test_without_id_fails_naming_the_test`: Test without id fails naming the test (LINT-ALL-018)
- `test_unknown_id_fails_naming_the_id`: Unknown id fails naming the id (LINT-ALL-018)
- `test_baseline_exempts_listed_files_and_stale_entries_fail`: Baseline exempts listed files and stale entries fail (LINT-ALL-018)
- `test_baseline_entry_needs_a_task_id`: Baseline entry needs a task id (LINT-ALL-018)
- `test_cases_are_due_only_when_their_phase_is_done_or_named`: Cases are due only when their phase is done or named (LINT-ALL-018)
- `test_postman_assertions_need_a_bracketed_id_except_setup_requests`: Postman assertions need a bracketed id except setup requests (LINT-ALL-018)
- `test_vitest_titles_need_a_bracketed_id`: Vitest titles need a bracketed id (LINT-ALL-018)
- `test_a_vitest_title_on_the_line_after_the_call_is_read`: A vitest title on the line after the call is read (LINT-ALL-018)
- `test_junit_results_show_in_the_matrix`: Junit results show in the matrix (LINT-ALL-018)
- `test_tc_option_selects_tests_by_case_id`: Tc option selects tests by case id (LINT-ALL-018)
- `test_malformed_tc_marker_is_a_usage_error`: Malformed tc marker is a usage error (LINT-ALL-018)

</details>

#### `backend/tests/unit/test_verify_ad.py`

**What it checks:** The ad check: a matching ad is verified; changed prices, invented numbers or claims, renamed brands and new or missing photos are caught.

**Tests:** 6 test functions, 6 runs with parameters. **Case IDs:** UT-VER-004, UT-VER-001, UT-VER-005, UT-VER-003, UT-VER-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_verify_ad.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_verify_ad.py::test_a_matching_ad_is_verified_on_every_check" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_matching_ad_is_verified_on_every_check`: A matching ad is verified on every check (UT-VER-004)
- `test_a_changed_price_is_an_issue`: A changed price is an issue (UT-VER-001)
- `test_an_invented_number_or_claim_in_the_words_is_an_issue`: An invented number or claim in the words is an issue (UT-VER-005)
- `test_a_claim_the_user_allowed_is_fine`: A claim the user allowed is fine (UT-VER-005)
- `test_a_renamed_brand_a_new_photo_and_a_missing_photo_are_caught`: A renamed brand a new photo and a missing photo are caught (UT-VER-003)
- `test_no_price_or_no_photo_means_cannot_verify_not_verified`: No price or no photo means cannot verify not verified (UT-VER-002, UT-VER-004)

</details>

#### `backend/tests/unit/test_verify_ad_cases.py`

**What it checks:** The UT-VER catalogue cases for the ad check, including text added on the picture.

**Tests:** 6 test functions, 8 runs with parameters. **Case IDs:** UT-VER-001, UT-VER-002, UT-VER-003, UT-VER-004, REG-025, SEC-AUTHZ-005, REG-045.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_verify_ad_cases.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_verify_ad_cases.py::test_a_price_mismatch_is_a_critical_issue_with_evidence" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_price_mismatch_is_a_critical_issue_with_evidence`: A price mismatch is a critical issue with evidence (UT-VER-001)
- `test_no_product_price_cannot_be_verified`: No product price cannot be verified (UT-VER-002)
- `test_a_changed_photo_warns_and_a_missing_photo_is_critical`: A changed photo warns and a missing photo is critical (UT-VER-003)
- `test_the_overall_result`: The overall result (3 cases; UT-VER-004)
- `test_extra_text_on_the_picture_is_checked_too`: Extra text on the picture is checked too (REG-025, SEC-AUTHZ-005)
- `test_a_hidden_added_text_is_checked_as_soon_as_it_is_shown`: A hidden added text is checked as soon as it is shown (REG-045)

</details>

#### `backend/tests/unit/test_verify_runner.py`

**What it checks:** scripts/verify.py: its stages, a JUnit file per step, reports/summary.md under 40 lines, and the exit code.

**Tests:** 22 test functions, 32 runs with parameters. **Case IDs:** LINT-ALL-019, REG-020, REG-019, REG-023, REG-024.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_verify_runner.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_verify_runner.py::test_tool_output_lines_become_failures_with_location_and_reason" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_tool_output_lines_become_failures_with_location_and_reason`: Tool output lines become failures with location and reason (8 cases; LINT-ALL-019)
- `test_pytest_junit_failures_carry_case_ids_and_the_failing_line`: Pytest junit failures carry case ids and the failing line (LINT-ALL-019)
- `test_vitest_junit_failures_take_the_bracketed_id`: Vitest junit failures take the bracketed id (LINT-ALL-019)
- `test_steps_write_junit_and_the_summary_and_a_failure_sets_the_exit_code`: Steps write junit and the summary and a failure sets the exit code (LINT-ALL-019)
- `test_pending_step_runs_once_its_task_is_done_and_a_missing_tool_fails`: Pending step runs once its task is done and a missing tool fails (LINT-ALL-019)
- `test_all_passing_exits_zero_and_says_pass`: All passing exits zero and says pass (LINT-ALL-019)
- `test_summary_stays_under_40_lines_and_lists_the_first_10_failures`: Summary stays under 40 lines and lists the first 10 failures (LINT-ALL-019)
- `test_summary_keeps_the_traceability_line`: Summary keeps the traceability line (LINT-ALL-019)
- `test_stages_contain_the_steps_of_the_testing_readme`: Stages contain the steps of the testing readme (4 cases; LINT-ALL-019)
- `test_fast_stage_uses_testmon_and_vitest_changed`: Fast stage uses testmon and vitest changed (LINT-ALL-019)
- `test_full_stage_uses_postgres_with_docker_and_warns_on_sqlite`: Full stage uses postgres with docker and warns on sqlite (LINT-ALL-019)
- `test_a_tool_that_promised_junit_and_wrote_none_fails`: A tool that promised junit and wrote none fails (LINT-ALL-019)
- `test_full_stage_uses_the_database_port_from_env_file`: Full stage uses the database port from env file (REG-020, LINT-ALL-019)
- `test_test_stack_has_its_own_compose_project_name`: Test stack has its own compose project name (REG-019, LINT-ALL-019)
- `test_newman_and_selenium_apis_have_separate_databases`: Newman and selenium apis have separate databases (REG-023, LINT-ALL-019)
- `test_only_one_service_builds_the_test_image`: Only one service builds the test image (REG-024, LINT-ALL-019)
- `test_full_stage_takes_the_database_from_test_database_url`: Full stage takes the database from test database url (LINT-ALL-019)
- `test_an_empty_test_database_url_means_sqlite_even_with_docker`: An empty test database url means sqlite even with docker (LINT-ALL-019)
- `test_without_test_database_url_the_choice_follows_docker`: Without test database url the choice follows docker (LINT-ALL-019)
- `test_skip_and_only_choose_steps_by_name_prefix`: Skip and only choose steps by name prefix (LINT-ALL-019)
- `test_e2e_stage_also_runs_the_api_scripts_ci_used_to_run_inline`: E2e stage also runs the api scripts ci used to run inline (LINT-ALL-019)
- `test_the_newman_stack_lets_the_demo_admin_in_on_compose_and_local_stacks`: The newman stack lets the demo admin in on compose and local stacks (LINT-ALL-019)

</details>

#### `backend/tests/unit/test_version_numbers.py`

**What it checks:** RENDERER_VERSION and RULESET_VERSION rise when the golden pictures, the layout tables or the decisions of the checks change.

**Tests:** 3 test functions. **Case IDs:** LINT-ALL-029.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_version_numbers.py -v
```

#### `backend/tests/unit/test_rule_engine.py`

**What it checks:** The rule engine: code and catalogue fit, what the catalogue decides, which findings count, and the code and values of each finding.

**Tests:** 12 test functions. **Case IDs:** none yet (proposed: UT-RULE-001..004).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_rule_engine.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_rule_engine.py::test_every_rule_of_the_catalogue_is_built_and_every_built_rule_is_in_it" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_rule_of_the_catalogue_is_built_and_every_built_rule_is_in_it`: Every rule of the catalogue is built and every built rule is in it
- `test_findings_name_their_rule_and_come_in_the_order_of_the_registry`: Findings name their rule and come in the order of the registry
- `test_a_rule_that_does_not_apply_finds_nothing_and_nothing_is_never_verified`: A rule that does not apply finds nothing and nothing is never verified
- `test_the_catalogue_decides_severity_module_and_what_blocks`: The catalogue decides severity module and what blocks
- `test_a_finding_keeps_a_severity_of_its_own`: A finding keeps a severity of its own
- `test_only_blocking_rules_decide_the_outcome`: Only blocking rules decide the outcome
- `test_a_built_rule_without_a_row_stops_the_check`: A built rule without a row stops the check
- `test_a_row_of_a_newer_version_is_left_out_with_a_warning`: A row of a newer version is left out with a warning
- `test_a_fix_is_optional`: A fix is optional
- `test_a_finding_carries_its_code_and_values`: A finding carries its code and values
- `test_the_contact_and_the_cutout_have_codes_too`: The contact and the cutout have codes too
- `test_a_problem_of_a_rule_that_only_advises_does_not_stop_the_ad`: A problem of a rule that only advises does not stop the ad

</details>

#### `backend/tests/unit/test_readability_rules.py`

**What it checks:** The six readability rules at their limits, and what the renderer measures in an ad.

**Tests:** 17 test functions. **Case IDs:** none yet (proposed: UT-READ-001..003).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_readability_rules.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_readability_rules.py::test_a_readable_ad_has_one_good_result_per_rule" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_readable_ad_has_one_good_result_per_rule`: A readable ad has one good result per rule
- `test_only_the_contrast_blocks`: Only the contrast blocks
- `test_the_contrast_follows_wcag`: The contrast follows wcag
- `test_small_letters_depend_on_the_format`: Small letters depend on the format
- `test_a_busy_background_counts_only_where_words_stand_on_it`: A busy background counts only where words stand on it
- `test_words_on_the_product`: Words on the product
- `test_words_outside_the_safe_zone`: Words outside the safe zone
- `test_too_many_words`: Too many words
- `test_an_ad_that_cannot_be_drawn_is_never_verified`: An ad that cannot be drawn is never verified
- `test_callers_without_a_picture_get_no_readability_results`: Callers without a picture get no readability results
- `test_the_standard_ads_are_readable`: The standard ads are readable
- `test_words_in_the_colour_of_the_ground_are_found`: Words in the colour of the ground are found
- `test_the_shape_of_a_button_is_what_counts_for_its_words`: The shape of a button is what counts for its words
- `test_stripes_behind_words_are_uneven_and_a_plain_ground_is_not`: Stripes behind words are uneven and a plain ground is not
- `test_hidden_pieces_are_not_measured_and_added_texts_are`: Hidden pieces are not measured and added texts are
- `test_the_product_is_its_photo_box_or_nothing_when_hidden`: The product is its photo box or nothing when hidden
- `test_measuring_does_not_change_the_picture`: Measuring does not change the picture

</details>

#### `backend/tests/unit/test_readability_of_designs.py`

**What it checks:** Every arrangement of the playbook is readable in every format; a cutout is measured by what is seen of it.

**Tests:** 2 test functions. **Case IDs:** none yet (proposed: UT-READ-003, UT-READ-004).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_readability_of_designs.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_readability_of_designs.py::test_every_arrangement_is_readable" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_arrangement_is_readable`: Every arrangement is readable
- `test_a_cutout_is_measured_by_what_is_seen_of_it`: A cutout is measured by what is seen of it

</details>

#### `backend/tests/unit/test_fact_rules.py`

**What it checks:** The discount, the last day of an offer, the logo, and claims in Bangla.

**Tests:** 14 test functions. **Case IDs:** none yet (proposed: UT-FACT-001..003, UT-GRD-017).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_fact_rules.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_fact_rules.py::test_a_discount_must_be_the_one_of_the_prices" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_discount_must_be_the_one_of_the_prices`: A discount must be the one of the prices
- `test_a_wrong_discount_blocks_and_says_what_is_right`: A wrong discount blocks and says what is right
- `test_added_words_count_unless_they_are_hidden`: Added words count unless they are hidden
- `test_a_discount_of_the_sellers_own_offer_may_be_about_something_else`: A discount of the sellers own offer may be about something else
- `test_the_price_before_must_be_higher`: The price before must be higher
- `test_without_a_price_before_there_is_no_maths`: Without a price before there is no maths
- `test_an_offer_that_is_over_blocks`: An offer that is over blocks
- `test_an_offer_without_a_last_day_is_not_checked`: An offer without a last day is not checked
- `test_the_logo_is_the_brands_and_whole_but_only_advises`: The logo is the brands and whole but only advises
- `test_no_logo_and_a_hidden_logo_are_not_checked`: No logo and a hidden logo are not checked
- `test_bangla_claims_need_support_like_english_ones`: Bangla claims need support like english ones
- `test_the_playbook_bans_the_claims_the_check_finds`: The playbook bans the claims the check finds
- `test_a_treat_to_eat_is_no_health_claim`: A treat to eat is no health claim
- `test_treating_an_illness_is_one`: Treating an illness is one

</details>

#### `backend/tests/unit/test_repair.py`

**What it checks:** Each fix, when it is kept, and when the repair stops.

**Tests:** 29 test functions. **Case IDs:** none yet (proposed: UT-FIX-001..005).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_repair.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_repair.py::test_a_clean_ad_is_left_as_it_is" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_clean_ad_is_left_as_it_is`: A clean ad is left as it is
- `test_the_price_comes_from_the_product`: The price comes from the product
- `test_without_a_price_of_the_product_nothing_is_made_up`: Without a price of the product nothing is made up
- `test_a_wrong_discount_is_worked_out_again_and_the_other_words_stay`: A wrong discount is worked out again and the other words stay
- `test_a_claim_without_support_gives_way_to_words_from_the_facts`: A claim without support gives way to words from the facts
- `test_the_writer_of_new_words_is_named`: The writer of new words is named
- `test_an_added_text_with_a_claim_is_hidden_and_not_thrown_away`: An added text with a claim is hidden and not thrown away
- `test_the_brand_and_its_contact_are_the_ones_of_today`: The brand and its contact are the ones of today
- `test_words_nobody_can_read_get_a_colour_that_can_be_read`: Words nobody can read get a colour that can be read
- `test_the_words_on_a_button_and_an_added_text_too`: The words on a button and an added text too
- `test_words_on_the_product_move_beside_it`: Words on the product move beside it
- `test_words_over_the_edge_are_moved_inside`: Words over the edge are moved inside
- `test_small_letters_get_bigger`: Small letters get bigger
- `test_only_the_wanted_rules_are_fixed`: Only the wanted rules are fixed
- `test_what_cannot_be_fixed_stays_found`: What cannot be fixed stays found
- `test_a_second_repair_changes_nothing`: A second repair changes nothing
- `test_the_new_photo_of_the_product_takes_the_place_of_the_old_one`: The new photo of the product takes the place of the old one
- `test_a_cutout_is_replaced_by_the_one_of_today_or_by_the_photo_itself`: A cutout is replaced by the one of today or by the photo itself
- `test_an_ad_with_the_whole_photo_does_not_get_a_cutout`: An ad with the whole photo does not get a cutout
- `test_a_photo_that_is_gone_or_damaged_has_to_be_uploaded_again`: A photo that is gone or damaged has to be uploaded again
- `test_a_wrong_picture_is_drawn_again_from_the_same_scene`: A wrong picture is drawn again from the same scene
- `test_a_picture_that_is_fine_is_not_drawn_again`: A picture that is fine is not drawn again
- `test_a_new_drawing_that_is_wrong_too_is_not_kept`: A new drawing that is wrong too is not kept
- `test_it_stops_after_two_rounds`: It stops after two rounds
- `test_a_fix_that_does_not_help_is_not_kept`: A fix that does not help is not kept
- `test_which_rules_can_repair`: Which rules can repair
- `test_new_words_are_asked_for_once_and_only_when_needed`: New words are asked for once and only when needed
- `test_new_words_that_do_not_help_are_not_used`: New words that do not help are not used
- `test_an_ad_from_a_suggestion_is_repaired_too`: An ad from a suggestion is repaired too

</details>

#### `backend/tests/unit/test_ai_critic.py`

**What it checks:** An AI's opinion on an ad: the questions, the answer, the limits, and the advice made of it.

**Tests:** 11 test functions. **Case IDs:** none yet (proposed: UT-CRIT-001..004).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_ai_critic.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_ai_critic.py::test_the_questions_hold_the_brief_as_data" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_questions_hold_the_brief_as_data`: The questions hold the brief as data
- `test_without_a_brief_nothing_is_asked_that_nobody_knows`: Without a brief nothing is asked that nobody knows
- `test_one_call_with_a_small_picture_gives_every_score`: One call with a small picture gives every score
- `test_an_answer_that_lacks_a_score_gets_one_more_try`: An answer that lacks a score gets one more try
- `test_what_was_not_asked_is_dropped`: What was not asked is dropped
- `test_notes_are_short_clean_and_may_be_missing`: Notes are short clean and may be missing
- `test_the_next_service_is_asked_when_a_quota_is_used_up`: The next service is asked when a quota is used up
- `test_opinions_leave_calls_for_the_photo_check`: Opinions leave calls for the photo check
- `test_the_app_asks_the_services_of_the_photo_check`: The app asks the services of the photo check
- `test_a_low_score_is_advice_and_never_blocks`: A low score is advice and never blocks
- `test_the_rule_says_nothing_without_an_opinion`: The rule says nothing without an opinion

</details>

#### `backend/tests/unit/test_read_back.py`

**What it checks:** How the server compares what was read with the ad's words, the rule, and where to read.

**Tests:** 15 test functions. **Case IDs:** none yet (proposed: UT-OCR-001..003).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_read_back.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_read_back.py::test_what_tesseract_reads_in_a_clear_ad_is_close_enough" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_what_tesseract_reads_in_a_clear_ad_is_close_enough`: What tesseract reads in a clear ad is close enough
- `test_what_a_person_reads_the_same_is_the_same`: What a person reads the same is the same
- `test_other_words_are_not_close_enough`: Other words are not close enough
- `test_words_without_any_letter_have_nothing_to_compare`: Words without any letter have nothing to compare
- `test_the_words_of_a_piece_come_from_the_ad`: The words of a piece come from the ad
- `test_each_text_is_read_with_the_languages_of_its_letters`: Each text is read with the languages of its letters
- `test_only_the_price_itself_is_read_not_the_old_one_beside_it`: Only the price itself is read not the old one beside it
- `test_the_edge_of_a_shape_is_not_read`: The edge of a shape is not read
- `test_nothing_is_said_when_nobody_read_the_picture`: Nothing is said when nobody read the picture
- `test_words_that_were_read_back_pass`: Words that were read back pass
- `test_words_that_were_not_read_back_are_named`: Words that were not read back are named
- `test_a_piece_the_browser_left_out_was_not_read`: A piece the browser left out was not read
- `test_an_empty_reading_proves_nothing`: An empty reading proves nothing
- `test_an_ad_without_words_proves_nothing_either`: An ad without words proves nothing either
- `test_the_reading_is_advice_and_cannot_change_the_result_of_an_ad`: The reading is advice and cannot change the result of an ad

</details>

#### `backend/tests/unit/test_shapes.py`

**What it checks:** The objects that the app draws over a background: who gets which, where they are, smooth edges, and older ads.

**Tests:** 15 test functions. **Case IDs:** none yet (proposed: UT-SHP-001..006).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_shapes.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_shapes.py::test_every_look_and_occasion_has_shapes_or_plainly_none" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_look_and_occasion_has_shapes_or_plainly_none`: Every look and occasion has shapes or plainly none
- `test_the_occasion_decides_before_the_look_and_brand_colours_alone_have_none`: The occasion decides before the look and brand colours alone have none
- `test_a_planned_ad_keeps_the_names_and_the_seed_of_its_shapes`: A planned ad keeps the names and the seed of its shapes
- `test_a_planned_ad_without_shapes_says_nothing_about_them`: A planned ad without shapes says nothing about them
- `test_every_shape_matches_its_golden`: Every shape matches its golden
- `test_shapes_stay_out_of_the_slots_of_every_arrangement`: Shapes stay out of the slots of every arrangement
- `test_shapes_make_room_for_what_the_seller_moves_and_adds`: Shapes make room for what the seller moves and adds
- `test_an_ad_without_any_room_is_drawn_without_shapes`: An ad without any room is drawn without shapes
- `test_the_moon_is_never_in_the_lower_half`: The moon is never in the lower half
- `test_the_seed_decides_where_they_are`: The seed decides where they are
- `test_edges_have_tones_in_between`: Edges have tones in between
- `test_an_ad_from_before_has_no_shapes_and_a_new_one_has`: An ad from before has no shapes and a new one has
- `test_shapes_nobody_knows_are_told`: Shapes nobody knows are told
- `test_they_lie_over_a_library_picture_a_painting_and_a_drawing_alike`: They lie over a library picture a painting and a drawing alike
- `test_a_picture_with_shapes_has_the_size_of_the_ad`: A picture with shapes has the size of the ad

</details>

#### `backend/tests/unit/test_plain_paintings.py`

**What it checks:** Prompts for a painter name no object, and a painting with objects, people or flags is refused.

**Tests:** 8 test functions. **Case IDs:** none yet (proposed: UT-BG-007..009).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_plain_paintings.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_plain_paintings.py::test_the_library_asks_for_no_object" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_library_asks_for_no_object`: The library asks for no object
- `test_the_moods_and_the_plans_of_the_rules_name_no_object`: The moods and the plans of the rules name no object
- `test_a_prompt_that_names_an_object_is_known`: A prompt that names an object is known
- `test_a_plan_that_wants_an_object_painted_gets_the_usual_prompt`: A plan that wants an object painted gets the usual prompt
- `test_the_planner_is_told_to_name_no_object`: The planner is told to name no object
- `test_writing_objects_people_and_flags_are_asked_for_in_one_call`: Writing objects people and flags are asked for in one call
- `test_a_vague_or_incomplete_answer_is_no_answer`: A vague or incomplete answer is no answer
- `test_the_prompt_of_a_mood_is_only_its_light_and_the_rules`: The prompt of a mood is only its light and the rules

</details>

#### `backend/tests/unit/test_product_pixels.py`

**What it checks:** The product in a drawn ad is compared with the seller's photo, and what the rule says about it.

**Tests:** 10 test functions. **Case IDs:** none yet (proposed: UT-INT-001..004).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/unit/test_product_pixels.py -v
.venv/bin/python -m pytest "backend/tests/unit/test_product_pixels.py::test_every_ad_as_it_is_drawn_shows_the_photo" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_ad_as_it_is_drawn_shows_the_photo`: Every ad as it is drawn shows the photo
- `test_enough_of_the_product_is_free_in_every_arrangement`: Enough of the product is free in every arrangement
- `test_a_small_change_on_the_product_is_found`: A small change on the product is found
- `test_a_product_that_looks_different_is_found`: A product that looks different is found
- `test_a_cutout_of_another_product_is_found_by_the_original_photo`: A cutout of another product is found by the original photo
- `test_words_on_the_product_are_left_out_and_counted`: Words on the product are left out and counted
- `test_a_hidden_or_unreadable_photo_has_nothing_to_compare`: A hidden or unreadable photo has nothing to compare
- `test_a_picture_that_cannot_be_the_ad_is_told`: A picture that cannot be the ad is told
- `test_the_rule_decides_by_the_squares`: The rule decides by the squares
- `test_without_a_look_there_is_no_result`: Without a look there is no result

</details>

### 4.2 Backend API tests (`backend/tests/api/`)

Real HTTP calls to the app in-process; every answer is also checked against the OpenAPI document.

#### `backend/tests/api/test_api_admin_health.py`

**What it checks:** Admin user list (filter, paging), the last admin cannot be demoted, CSV export defuses spreadsheet formulas, and the AI provider status names providers without leaking keys.

**Tests:** 4 test functions, 4 runs with parameters. **Case IDs:** API-ADMIN-001, API-ADMIN-002, API-ADMIN-003, API-HEALTH-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_admin_health.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_admin_health.py::test_the_user_list_filters_and_pages" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_user_list_filters_and_pages`: The user list filters and pages (API-ADMIN-001)
- `test_the_last_admin_cannot_be_demoted`: The last admin cannot be demoted (API-ADMIN-002)
- `test_csv_export_defuses_formulas`: Csv export defuses formulas (API-ADMIN-003)
- `test_provider_status_names_providers_and_leaks_nothing`: Provider status names providers and leaks nothing (API-HEALTH-002)

</details>

#### `backend/tests/api/test_api_ads.py`

**What it checks:** The ad endpoints end to end over HTTP: making a draft with its picture, sizes, editing text and layout, AI rewrite, list paging, the check (verify) report, and that approval and download wait for a current, passing check.

**Tests:** 14 test functions, 14 runs with parameters. **Case IDs:** API-AD-001, API-AD-002, API-AD-003, API-AD-004, API-AD-005, API-AD-006, API-AD-007, API-AD-008, API-AD-009, API-VER-001, API-VER-002, API-VER-003, API-APPR-001, API-APPR-002, UT-VER-003.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_ads.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_ads.py::test_a_draft_ad_comes_with_its_picture" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_draft_ad_comes_with_its_picture`: A draft ad comes with its picture (API-AD-001)
- `test_a_product_without_a_photo_gets_no_ad`: A product without a photo gets no ad (API-AD-002)
- `test_an_unknown_size_is_refused_naming_the_valid_ones`: An unknown size is refused naming the valid ones (API-AD-003)
- `test_an_edit_cancels_the_approval`: An edit cancels the approval (API-AD-004)
- `test_empty_text_is_refused`: Empty text is refused (API-AD-005)
- `test_a_layout_edit_is_kept_and_changes_the_picture`: A layout edit is kept and changes the picture (API-AD-006)
- `test_rewrite_with_ai_replaces_the_field`: Rewrite with ai replaces the field (API-AD-007)
- `test_rewrite_without_ai_is_refused_and_changes_nothing`: Rewrite without ai is refused and changes nothing (API-AD-008)
- `test_the_ad_list_pages_newest_first`: The ad list pages newest first (API-AD-009)
- `test_a_clean_ad_is_verified`: A clean ad is verified (API-VER-001)
- `test_a_price_change_after_the_ad_is_found`: A price change after the ad is found (API-VER-002)
- `test_a_report_goes_stale_after_an_edit`: A report goes stale after an edit (API-VER-003)
- `test_approval_needs_a_current_verified_report`: Approval needs a current verified report (API-APPR-001)
- `test_download_waits_for_approval`: Download waits for approval (API-APPR-002)

</details>

#### `backend/tests/api/test_api_auth.py`

**What it checks:** Sign-up, sign-in, sign-out, session cookies (flags, expiry), password change, profile and avatar, suspended users, and the admin sign-in with the secret word.

**Tests:** 17 test functions, 19 runs with parameters. **Case IDs:** API-AUTH-001, API-AUTH-002, API-AUTH-003, API-AUTH-004, API-AUTH-005, API-AUTH-006, API-AUTH-007, API-AUTH-008, API-AUTH-009, API-AUTH-010, API-AUTH-011, API-AUTH-012, API-AUTH-013, API-ADMIN-006, API-FUZZ-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_auth.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_auth.py::test_sign_up_returns_the_user_and_a_safe_session_cookie" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_sign_up_returns_the_user_and_a_safe_session_cookie`: Sign up returns the user and a safe session cookie (API-AUTH-001)
- `test_the_session_cookie_is_secure_in_production`: The session cookie is secure in production (API-AUTH-001)
- `test_duplicate_email_is_refused_whatever_the_case`: Duplicate email is refused whatever the case (API-AUTH-002)
- `test_weak_password_is_refused_with_the_policy`: Weak password is refused with the policy (API-AUTH-003)
- `test_sign_in_sets_a_new_cookie_and_creates_a_session`: Sign in sets a new cookie and creates a session (API-AUTH-004)
- `test_wrong_password_and_unknown_email_get_the_same_answer`: Wrong password and unknown email get the same answer (API-AUTH-005)
- `test_a_suspended_user_is_refused`: A suspended user is refused (API-AUTH-006)
- `test_sign_out_ends_the_session_and_clears_the_cookie`: Sign out ends the session and clears the cookie (API-AUTH-007)
- `test_an_expired_session_is_refused_and_deleted`: An expired session is refused and deleted (API-AUTH-008)
- `test_changing_the_password_retires_the_old_one`: Changing the password retires the old one and signs out the other browsers (API-AUTH-009)
- `test_profile_update_saves_name_and_language`: Profile update saves name and language (API-AUTH-010)
- `test_avatar_upload_get_and_delete`: Avatar upload get and delete (API-AUTH-011)
- `test_admin_sign_in_needs_the_secret_word`: Admin sign in needs the secret word (API-AUTH-012)
- `test_admin_routes_need_an_admin_verified_session`: Admin routes need an admin verified session (API-AUTH-013)
- `test_the_admin_session_route_says_who_may_use_the_console`: The admin session route says who may use the console (API-AUTH-013, API-ADMIN-006)
- `test_admin_routes_refuse_an_anonymous_caller`: Admin routes refuse an anonymous caller (API-AUTH-013)
- `test_an_email_with_a_nul_character_is_refused_not_a_server_error`: An email with a nul character is refused not a server error (3 cases; API-FUZZ-001)

</details>

#### `backend/tests/api/test_api_brand_profile.py`

**What it checks:** The brand profile over HTTP: saved, changed and refused values, the palette, and the colours of a logo.

**Tests:** 11 test functions. **Case IDs:** none yet (proposed: API-BRAND-006..009).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_brand_profile.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_brand_profile.py::test_a_profile_is_saved_and_read_back" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_profile_is_saved_and_read_back`: A profile is saved and read back
- `test_a_brand_without_a_profile_has_an_empty_one`: A brand without a profile has an empty one
- `test_a_change_touches_only_what_was_sent`: A change touches only what was sent
- `test_the_palette_is_the_first_five_colours`: The palette is the first five colours
- `test_a_phrase_cannot_be_wanted_and_forbidden`: A phrase cannot be wanted and forbidden
- `test_rude_words_are_refused`: Rude words are refused
- `test_a_brand_may_forbid_a_rude_word`: A brand may forbid a rude word
- `test_a_wrong_number_names_its_field`: A wrong number names its field
- `test_the_colours_of_a_logo_before_and_after_it_is_saved`: The colours of a logo before and after it is saved
- `test_a_file_that_is_no_logo_has_no_colours`: A file that is no logo has no colours
- `test_another_persons_logo_is_not_found`: Another persons logo is not found

</details>

#### `backend/tests/api/test_api_briefs.py`

**What it checks:** Audiences, briefs and the draft of a brief over HTTP, with and without an AI.

**Tests:** 18 test functions. **Case IDs:** none yet (proposed: API-AUDIENCE-001..002, API-BRIEF-001..005).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_briefs.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_briefs.py::test_an_audience_is_saved_changed_and_read_back" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_an_audience_is_saved_changed_and_read_back`: An audience is saved changed and read back
- `test_refused_audiences`: Refused audiences
- `test_an_archived_audience_is_hidden_closed_and_comes_back`: An archived audience is hidden closed and comes back
- `test_a_brief_needs_a_product_and_a_goal_and_the_rest_has_defaults`: A brief needs a product and a goal and the rest has defaults
- `test_language_and_size_follow_the_buyers`: Language and size follow the buyers
- `test_a_change_touches_only_what_was_sent`: A change touches only what was sent
- `test_a_brief_that_says_too_little_or_too_much_is_refused`: A brief that says too little or too much is refused
- `test_an_offer_is_an_old_price_or_words`: An offer is an old price or words
- `test_a_product_without_photo_or_price_gets_no_brief`: A product without photo or price gets no brief
- `test_archived_things_get_no_new_brief`: Archived things get no new brief
- `test_a_brief_is_archived_and_restored_with_its_product`: A brief is archived and restored with its product
- `test_somebody_elses_audience_is_not_found`: Somebody elses audience is not found
- `test_briefs_of_one_product`: Briefs of one product
- `test_one_ai_call_fills_the_form_and_stores_nothing`: One ai call fills the form and stores nothing
- `test_a_reply_of_the_wrong_shape_gets_one_repair`: A reply of the wrong shape gets one repair
- `test_without_an_ai_rules_fill_the_form`: Without an ai rules fill the form
- `test_the_chosen_product_and_an_own_audience_count`: The chosen product and an own audience count
- `test_refused_drafts`: Refused drafts

</details>

#### `backend/tests/api/test_api_catalogue.py`

**What it checks:** Brands and products over HTTP: unique brand names, archived brands, logo size, price echo as text, invalid values and rude words refused, photos kept byte for byte, duplicate photos flagged, readiness, and AI or basic ad copy.

**Tests:** 13 test functions, 16 runs with parameters. **Case IDs:** API-BRAND-001, API-BRAND-002, API-BRAND-003, REG-013, API-BRAND-004, API-PROD-001, REG-012, API-PROD-002, API-PROD-003, API-PROD-004, API-PROD-005, API-PROD-006, API-PROD-007, API-PROD-008, UT-IMG-006, REG-047.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_catalogue.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_catalogue.py::test_a_new_brand_is_listed" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_new_brand_is_listed`: A new brand is listed (API-BRAND-001)
- `test_brand_names_are_unique_among_active_brands_whatever_the_case`: Brand names are unique among active brands whatever the case (API-BRAND-002)
- `test_an_archived_brand_cannot_be_edited_until_restored`: An archived brand cannot be edited until restored (API-BRAND-003)
- `test_logo_must_be_big_enough`: Logo must be big enough (REG-013, API-BRAND-004)
- `test_a_product_echoes_its_values_with_the_price_as_a_string`: A product echoes its values with the price as a string (API-PROD-001)
- `test_invalid_product_values_are_refused`: Invalid product values are refused (4 cases; REG-012, API-PROD-002)
- `test_rude_words_in_a_product_name_are_refused`: Rude words in a product name are refused (API-PROD-003)
- `test_the_photo_is_kept_byte_for_byte`: The photo is kept byte for byte (API-PROD-004)
- `test_a_photo_too_small_for_an_ad_is_refused_and_the_old_one_stays`: A photo too small for an ad is refused and the old one stays (UT-IMG-006, REG-047)
- `test_the_same_photo_on_another_product_is_flagged`: The same photo on another product is flagged (API-PROD-005)
- `test_a_product_without_a_photo_cannot_be_drawn`: A product without a photo cannot be drawn (API-PROD-006)
- `test_generated_copy_with_fake_ai_is_grounded_and_not_saved`: Generated copy with fake ai is grounded and not saved (API-PROD-007)
- `test_generated_copy_without_ai_is_basic_with_a_warning`: Generated copy without ai is basic with a warning (API-PROD-008)

</details>

#### `backend/tests/api/test_api_email.py`

**What it checks:** The sign-up email policy over HTTP: disposable and undeliverable addresses are refused, a real domain is accepted, a typo domain asks for confirmation.

**Tests:** 4 test functions, 4 runs with parameters. **Case IDs:** API-EMAIL-001, SEC-EMAIL-002, API-EMAIL-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_email.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_email.py::test_disposable_address_refused" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_disposable_address_refused`: Disposable address refused (API-EMAIL-001, SEC-EMAIL-002)
- `test_undeliverable_domain_refused`: Undeliverable domain refused (API-EMAIL-002, SEC-EMAIL-002)
- `test_deliverable_domain_accepted`: Deliverable domain accepted (API-EMAIL-002)
- `test_typo_domain_needs_confirmation`: Typo domain needs confirmation (API-EMAIL-001)

</details>

#### `backend/tests/api/test_api_email_links.py`

**What it checks:** Email confirmation for older accounts by code or link, wrong-code lockout, resend limits (one a minute, five a day), code expiry, and password reset (no leak, single use, revokes sessions, 30-minute link).

**Tests:** 11 test functions, 11 runs with parameters. **Case IDs:** API-EMAIL-003, API-EMAIL-004, API-EMAIL-005, API-EMAIL-006, API-EMAIL-007, SEC-EMAIL-001, API-EMAIL-008, API-EMAIL-009, API-EMAIL-010, API-EMAIL-011, SEC-EMAIL-003.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_email_links.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_email_links.py::test_code_and_link_sent_onold_account" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_code_and_link_sent_onold_account`: Code and link sent onold account (API-EMAIL-003)
- `test_unverified_user_blocked_from_creating`: Unverified user blocked from creating (API-EMAIL-004)
- `test_verify_with_code_then_reuse_is_refused`: Verify with code then reuse is refused (API-EMAIL-005)
- `test_verify_with_link_redirects_to_the_app`: Verify with link redirects to the app (API-EMAIL-006)
- `test_five_wrong_codes_then_the_right_one_needs_a_new_code`: Five wrong codes then the right one needs a new code (API-EMAIL-007, SEC-EMAIL-001)
- `test_resend_within_a_minute_is_refused_with_retry_after`: Resend within a minute is refused with retry after (API-EMAIL-008, SEC-EMAIL-001)
- `test_at_most_five_emails_a_day`: At most five emails a day (SEC-EMAIL-001)
- `test_expired_code`: Expired code (API-EMAIL-009)
- `test_password_reset_request_does_not_leak`: Password reset request does not leak (API-EMAIL-010)
- `test_password_reset_complete_revokes_sessions_and_is_single_use`: Password reset complete revokes sessions and is single use (API-EMAIL-011, SEC-EMAIL-003)
- `test_reset_link_expires_after_thirty_minutes`: Reset link expires after thirty minutes (SEC-EMAIL-003)

</details>

#### `backend/tests/api/test_api_fuzz.py`

**What it checks:** Schemathesis generates many random requests for every API operation and checks each answer is documented, has the right content type and schema, and is never a server error.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** API-FUZZ-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_fuzz.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_fuzz.py::test_every_operation_answers_as_documented" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_operation_answers_as_documented`: Every operation answers as documented (API-FUZZ-001)

</details>

#### `backend/tests/api/test_api_headers_csrf.py`

**What it checks:** Security headers on every answer (CSP, HSTS in production only, no framing, React inline script allowed by hash) and the CSRF double-submit token: cookie set, header required for signed-in changes, other sites refused.

**Tests:** 20 test functions, 24 runs with parameters. **Case IDs:** SEC-HDR-001, SEC-CSRF-001 (proposed: SEC-HDR-003).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_headers_csrf.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_headers_csrf.py::test_headers_every_response_carries_the_security_headers" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_headers_every_response_carries_the_security_headers`: Headers every response carries the security headers (3 cases; SEC-HDR-001)
- `test_headers_csp_limits_the_api_to_itself_and_forbids_framing`: Headers csp limits the api to itself and forbids framing (SEC-HDR-001)
- `test_headers_error_answers_carry_them_too`: Headers error answers carry them too (SEC-HDR-001)
- `test_headers_hsts_is_sent_in_production_only`: Headers hsts is sent in production only (SEC-HDR-001)
- `test_headers_inline_scripts_of_the_react_page_are_allowed_by_hash_only`: Headers inline scripts of the react page are allowed by hash only (SEC-HDR-001)
- `test_headers_the_built_react_page_policy_covers_its_inline_script`: Headers the built react page policy covers its inline script (SEC-HDR-001)
- `test_headers_inline_styles_of_the_react_page_are_allowed_by_hash_only`: Headers inline styles of the react page are allowed by hash only (SEC-HDR-001)
- `test_headers_no_answer_allows_inline_styles`: Headers no answer allows inline styles (SEC-HDR-001)
- `test_csrf_first_response_sets_a_readable_token_cookie`: Csrf first response sets a readable token cookie (SEC-CSRF-001)
- `test_csrf_token_stays_the_same_once_set`: Csrf token stays the same once set (SEC-CSRF-001)
- `test_csrf_signed_in_change_without_the_header_is_refused`: Csrf signed in change without the header is refused (3 cases; SEC-CSRF-001)
- `test_csrf_signed_in_change_with_another_token_is_refused_and_does_nothing`: Csrf signed in change with another token is refused and does nothing (SEC-CSRF-001)
- `test_csrf_signed_in_change_with_the_cookie_token_goes_through`: Csrf signed in change with the cookie token goes through (SEC-CSRF-001)
- `test_csrf_reading_needs_no_token`: Csrf reading needs no token (SEC-CSRF-001)
- `test_csrf_signing_up_needs_no_token_before_there_is_a_session`: Csrf signing up needs no token before there is a session (SEC-CSRF-001)
- `test_csrf_a_change_from_another_site_is_refused_even_without_a_session`: Csrf a change from another site is refused even without a session (SEC-CSRF-001)
- `test_csrf_the_sites_own_origin_is_accepted`: Csrf the sites own origin is accepted (SEC-CSRF-001)
- `test_csrf_the_refusal_hands_a_client_without_a_cookie_a_new_one`: Csrf the refusal hands a client without a cookie a new one (SEC-CSRF-001)
- `test_csrf_the_refusal_carries_the_security_headers_and_request_id`: Csrf the refusal carries the security headers and request id (SEC-CSRF-001)

</details>

#### `backend/tests/api/test_api_input_limits.py`

**What it checks:** Numbers too big for the database (ids, prices) get a 422 answer, never a 500.

**Tests:** 3 test functions, 20 runs with parameters. **Case IDs:** REG-014.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_input_limits.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_input_limits.py::test_an_out_of_range_number_is_refused" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_an_out_of_range_number_is_refused`: An out of range number is refused (16 cases; REG-014)
- `test_an_out_of_range_user_id_is_refused`: An out of range user id is refused (3 cases; REG-014)
- `test_an_out_of_range_brand_id_in_a_body_is_refused`: An out of range brand id in a body is refused (REG-014)

</details>

#### `backend/tests/api/test_api_render.py`

**What it checks:** The render spec with its cache headers, the background pictures, and previews: what they show, refuse, limit and never store.

**Tests:** 10 test functions. **Case IDs:** API-RND-001, API-RND-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_render.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_render.py::test_the_spec_is_kept_by_the_browser_and_asked_for_again_by_its_version" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_spec_is_kept_by_the_browser_and_asked_for_again_by_its_version`: The spec is kept by the browser and asked for again by its version (API-RND-001)
- `test_every_background_of_the_spec_has_its_picture`: Every background of the spec has its picture (API-RND-001)
- `test_a_preview_shows_the_change_and_saves_nothing`: A preview shows the change and saves nothing (API-RND-002)
- `test_a_preview_is_what_saving_the_same_change_draws`: A preview is what saving the same change draws (API-RND-002)
- `test_a_preview_without_changes_shows_the_saved_ad`: A preview without changes shows the saved ad (API-RND-002)
- `test_an_approval_survives_a_preview`: An approval survives a preview (API-RND-002)
- `test_a_change_that_cannot_be_saved_has_no_preview`: A change that cannot be saved has no preview (API-RND-002)
- `test_words_that_cannot_be_saved_have_no_preview`: Words that cannot be saved have no preview (API-RND-002)
- `test_a_preview_needs_the_ads_own_workspace`: A preview needs the ads own workspace (API-RND-002)
- `test_previews_have_a_limit_of_their_own`: Previews have a limit of their own (API-RND-002)

</details>

#### `backend/tests/api/test_api_security.py`

**What it checks:** Security at the API: only scrypt password hashes are stored, production cookie flags, new token on sign-in, hashed session tokens, price tampering, SQL and prompt injection, crafted images, decompression bombs and 50 MB uploads.

**Tests:** 10 test functions, 17 runs with parameters. **Case IDs:** SEC-AUTHN-001, SEC-SESS-001, SEC-SESS-002, SEC-SESS-003, SEC-AUTHZ-005, REG-025, SEC-INJ-001, SEC-INJ-004, SEC-UPL-002, SEC-UPL-003, SEC-UPL-004.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_security.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_security.py::test_only_an_scrypt_hash_of_the_password_is_stored_or_logged" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_only_an_scrypt_hash_of_the_password_is_stored_or_logged`: Only an scrypt hash of the password is stored or logged (SEC-AUTHN-001)
- `test_the_production_cookie_has_every_flag_and_no_domain`: The production cookie has every flag and no domain (SEC-SESS-001)
- `test_signing_in_issues_a_new_token_and_ends_the_one_sent`: Signing in issues a new token and ends the one sent (SEC-SESS-002)
- `test_sessions_store_only_the_sha256_of_the_token`: Sessions store only the sha256 of the token (SEC-SESS-003)
- `test_the_price_on_an_ad_cannot_be_changed_from_the_client`: The price on an ad cannot be changed from the client (SEC-AUTHZ-005, REG-025)
- `test_sql_payloads_are_stored_literally_and_never_break_a_query`: Sql payloads are stored literally and never break a query (5 cases; SEC-INJ-001)
- `test_an_injected_instruction_cannot_change_the_price`: An injected instruction cannot change the price (SEC-INJ-004)
- `test_a_crafted_image_is_kept_only_as_an_image_and_served_inertly`: A crafted image is kept only as an image and served inertly (3 cases; SEC-UPL-002)
- `test_a_decompression_bomb_is_refused_before_decoding`: A decompression bomb is refused before decoding (SEC-UPL-003)
- `test_a_50_mb_upload_is_refused_without_reading_it_all`: A 50 mb upload is refused without reading it all (2 cases; SEC-UPL-004)

</details>

#### `backend/tests/api/test_api_signup_code.py`

**What it checks:** Sign-up waits for the emailed 6-digit code: no account until the right code, five wrong tries lock it, expiry, resend limits, the code works only for its own attempt, and the email has text and HTML parts with no links.

**Tests:** 11 test functions, 11 runs with parameters. **Case IDs:** API-EMAIL-003, API-EMAIL-005, API-EMAIL-007, SEC-EMAIL-001, API-EMAIL-009, API-EMAIL-008.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_signup_code.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_signup_code.py::test_sign_up_emails_a_code_and_makes_no_account_yet" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_sign_up_emails_a_code_and_makes_no_account_yet`: Sign up emails a code and makes no account yet (API-EMAIL-003)
- `test_the_right_code_creates_a_confirmed_account_and_signs_in`: The right code creates a confirmed account and signs in (API-EMAIL-005)
- `test_five_wrong_codes_lock_the_attempt`: Five wrong codes lock the attempt (API-EMAIL-007, SEC-EMAIL-001)
- `test_an_expired_code_is_refused_and_a_new_one_works`: An expired code is refused and a new one works (API-EMAIL-009)
- `test_resend_waits_a_minute_and_five_codes_a_day`: Resend waits a minute and five codes a day (API-EMAIL-008, SEC-EMAIL-001)
- `test_a_code_works_only_for_the_attempt_it_was_sent_for`: A code works only for the attempt it was sent for (SEC-EMAIL-001)
- `test_an_unknown_or_old_attempt_says_to_start_again`: An unknown or old attempt says to start again
- `test_an_address_that_already_has_an_account_is_refused_before_any_email`: An address that already has an account is refused before any email
- `test_when_the_email_cannot_be_sent_nothing_is_kept`: When the email cannot be sent nothing is kept
- `test_the_code_must_be_six_digits`: The code must be six digits
- `test_the_code_email_has_a_text_and_an_html_version_and_no_links`: The code email has a text and an html version and no links

</details>

#### `backend/tests/api/test_api_rule_catalogue.py`

**What it checks:** The rule engine with the database: rules read from check_rules, advice that does not stop an approval, stored codes and values, migration 0062.

**Tests:** 6 test functions. **Case IDs:** none yet (proposed: API-VER-005, API-VER-006, IT-DB-023).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_rule_catalogue.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_rule_catalogue.py::test_the_catalogue_is_read_from_the_database" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_catalogue_is_read_from_the_database`: The catalogue is read from the database
- `test_a_finding_keeps_its_rule_code_and_values`: A finding keeps its rule code and values
- `test_a_rule_that_only_advises_does_not_stop_the_approval`: A rule that only advises does not stop the approval
- `test_nothing_is_stored_when_a_rule_has_no_row`: Nothing is stored when a rule has no row
- `test_a_finding_from_before_has_no_code`: A finding from before has no code
- `test_the_columns_come_go_and_come_back`: The columns come go and come back

</details>

#### `backend/tests/api/test_api_readability.py`

**What it checks:** Words nobody can read stop the approval and the answer names the rule; advice does not; an ad that cannot be drawn; migration 0063.

**Tests:** 5 test functions. **Case IDs:** API-APPR-004 (proposed: API-VER-007, IT-DB-024).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_readability.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_readability.py::test_words_nobody_can_read_stop_the_approval_and_the_answer_names_the_rule" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_words_nobody_can_read_stop_the_approval_and_the_answer_names_the_rule`: Words nobody can read stop the approval and the answer names the rule
- `test_a_version_that_was_not_checked_names_no_rule`: A version that was not checked names no rule
- `test_advice_is_shown_and_the_ad_can_be_approved`: Advice is shown and the ad can be approved
- `test_an_ad_that_cannot_be_drawn_is_not_verified`: An ad that cannot be drawn is not verified
- `test_the_rules_come_go_and_come_back`: The rules come go and come back

</details>

#### `backend/tests/api/test_api_fact_rules.py`

**What it checks:** An offer that ended and a wrong discount stop the approval; a new, lost or changed logo is advice; migration 0064.

**Tests:** 5 test functions. **Case IDs:** none yet (proposed: API-VER-008, API-VER-009, IT-DB-025).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_fact_rules.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_fact_rules.py::test_an_ad_cannot_be_approved_after_its_offer_ended" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_an_ad_cannot_be_approved_after_its_offer_ended`: An ad cannot be approved after its offer ended
- `test_a_wrong_discount_stops_the_approval`: A wrong discount stops the approval
- `test_a_new_logo_is_advice_until_the_ad_is_saved_again`: A new logo is advice until the ad is saved again
- `test_a_logo_that_is_gone_or_changed_in_storage_is_noticed`: A logo that is gone or changed in storage is noticed
- `test_the_rules_come_go_and_come_back`: The rules come go and come back

</details>

#### `backend/tests/api/test_api_repair.py`

**What it checks:** A repair makes a checked, unapproved version and records what was fixed; migration 0065.

**Tests:** 13 test functions. **Case IDs:** none yet (proposed: API-FIX-001..004, IT-DB-026).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_repair.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_repair.py::test_a_repair_is_a_new_version_that_still_needs_approval" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_repair_is_a_new_version_that_still_needs_approval`: A repair is a new version that still needs approval
- `test_a_second_fix_makes_no_version`: A second fix makes no version
- `test_without_a_body_everything_is_repaired`: Without a body everything is repaired
- `test_an_approval_stays_when_there_was_nothing_to_fix`: An approval stays when there was nothing to fix
- `test_only_the_named_rule_is_fixed`: Only the named rule is fixed
- `test_a_wrong_wish_is_refused`: A wrong wish is refused
- `test_an_ad_of_another_workspace_does_not_exist`: An ad of another workspace does not exist
- `test_a_change_during_the_repair_is_not_overwritten`: A change during the repair is not overwritten
- `test_the_column_comes_goes_and_comes_back`: The column comes goes and comes back
- `test_each_result_says_whether_it_stops_the_approval_and_can_be_repaired`: Each result says whether it stops the approval and can be repaired
- `test_a_new_photo_of_the_product_can_be_put_into_the_ad`: A new photo of the product can be put into the ad
- `test_a_damaged_picture_is_drawn_again`: A damaged picture is drawn again
- `test_a_problem_nobody_can_repair_says_so`: A problem nobody can repair says so

</details>

#### `backend/tests/api/test_api_opinion.py`

**What it checks:** An AI's opinion is added to the check of a version: advice only, once per version; migration 0070.

**Tests:** 11 test functions. **Case IDs:** none yet (proposed: API-VER-012..014, IT-DB-030).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_opinion.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_opinion.py::test_a_low_score_is_added_as_advice_and_keeps_the_approval" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_low_score_is_added_as_advice_and_keeps_the_approval`: A low score is added as advice and keeps the approval
- `test_a_good_opinion_does_not_make_a_wrong_ad_right`: A good opinion does not make a wrong ad right
- `test_one_version_is_asked_about_once_and_an_edit_drops_the_opinion`: One version is asked about once and an edit drops the opinion
- `test_reading_the_words_keeps_the_opinion`: Reading the words keeps the opinion
- `test_without_an_answer_nothing_changes`: Without an answer nothing changes
- `test_it_needs_the_version_that_is_shown_and_its_check`: It needs the version that is shown and its check
- `test_an_ad_that_changed_meanwhile_gets_no_opinion`: An ad that changed meanwhile gets no opinion
- `test_it_can_be_a_job`: It can be a job
- `test_an_ad_from_a_brief_is_judged_for_its_buyers`: An ad from a brief is judged for its buyers
- `test_the_page_learns_whether_it_can_ask`: The page learns whether it can ask
- `test_the_rule_comes_goes_and_comes_back`: The rule comes goes and comes back

</details>

#### `backend/tests/api/test_api_read_back.py`

**What it checks:** The server judges what a browser read: advice only, for the checked current version; migration 0066.

**Tests:** 11 test functions. **Case IDs:** none yet (proposed: API-VER-010, API-VER-011, IT-DB-027).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_read_back.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_read_back.py::test_the_browser_learns_where_to_look_but_not_what_it_should_find" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_browser_learns_where_to_look_but_not_what_it_should_find`: The browser learns where to look but not what it should find
- `test_a_right_reading_is_added_to_the_check`: A right reading is added to the check
- `test_a_second_reading_takes_the_place_of_the_first`: A second reading takes the place of the first
- `test_a_bad_reading_is_advice_and_keeps_the_approval`: A bad reading is advice and keeps the approval
- `test_a_good_reading_does_not_make_a_wrong_ad_right`: A good reading does not make a wrong ad right
- `test_checking_the_same_version_again_keeps_the_reading_and_an_edit_drops_it`: Checking the same version again keeps the reading and an edit drops it
- `test_a_reading_needs_the_version_that_is_shown_and_its_check`: A reading needs the version that is shown and its check
- `test_a_wrong_reading_is_refused`: A wrong reading is refused
- `test_an_ad_of_another_workspace_does_not_exist`: An ad of another workspace does not exist
- `test_the_page_can_get_the_bytes_of_the_version_it_reads`: The page can get the bytes of the version it reads
- `test_the_rule_comes_goes_and_comes_back`: The rule comes goes and comes back

</details>

#### `backend/tests/api/test_api_words.py`

**What it checks:** The answers of the API carry the code and values of their sentences.

**Tests:** 10 test functions. **Case IDs:** none yet (proposed: API-MSG-001).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_words.py -v
```

<details><summary>Every test in this file</summary>

- `test_a_refusal`: A refusal
- `test_refusals_of_the_framework_and_the_sign_in`: Refusals of the framework and the sign in
- `test_a_forged_request`: A forged request
- `test_each_problem_of_a_form`: Each problem of a form
- `test_a_sentence_inside_a_sentence`: A sentence inside a sentence
- `test_what_a_product_still_needs`: What a product still needs
- `test_a_plain_answer`: A plain answer
- `test_what_a_check_did_not_look_at`: What a check did not look at
- `test_a_remark_about_a_photo`: A remark about a photo
- `test_notifications_of_the_site_and_of_a_person`: Notifications of the site and of a person

</details>

#### `backend/tests/api/test_api_product_pixels.py`

**What it checks:** A finished picture that does not show the seller's photo cannot be approved; migration 0067.

**Tests:** 6 test functions. **Case IDs:** none yet (proposed: API-INT-001).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/api/test_api_product_pixels.py -v
.venv/bin/python -m pytest "backend/tests/api/test_api_product_pixels.py::test_an_ad_as_it_was_drawn_passes" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_an_ad_as_it_was_drawn_passes`: An ad as it was drawn passes
- `test_a_changed_product_in_the_picture_takes_the_approval_back`: A changed product in the picture takes the approval back
- `test_a_picture_that_is_gone_is_a_problem_until_the_ad_is_saved_again`: A picture that is gone is a problem until the ad is saved again
- `test_a_picture_of_an_older_renderer_is_not_called_changed`: A picture of an older renderer is not called changed
- `test_a_repair_looks_at_the_new_picture`: A repair looks at the new picture
- `test_the_rule_comes_goes_and_comes_back`: The rule comes goes and comes back

</details>

### 4.3 Backend integration tests (`backend/tests/integration/`)

The app with its database (SQLite by default, PostgreSQL with `make test-pg`), storage and mail sink.

#### `backend/tests/integration/test_admin_api.py`

**What it checks:** The admin console API: secret-word sign-in, who may enter, logging of admin sign-ins and actions, overview numbers, user search and paging, suspend and restore, promote and demote safeguards, sign-out everywhere, CSV exports, and what a user made.

**Tests:** 36 test functions, 36 runs with parameters. **Case IDs:** API-AUTH-012, API-AUTH-013, SEC-AUTHN-003, SEC-AUTHN-005, SEC-LOG-002, REG-011, API-AUTH-015, SEC-AUTHZ-003, API-ADMIN-004, API-ADMIN-001, API-ADMIN-005, SEC-LOG-001, API-ADMIN-002, SEC-SESS-004, API-ADMIN-003, SEC-INJ-003, API-NOTIF-001, API-NOTIF-002, API-NOTIF-003, API-NOTIF-004, API-REPORT-001, API-REPORT-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_admin_api.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_admin_api.py::test_admin_login_cannot_be_used_to_become_admin" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_admin_login_cannot_be_used_to_become_admin`: Admin login cannot be used to become admin (API-AUTH-012)
- `test_signed_out_gets_401_and_normal_user_gets_403`: Signed out gets 401 and normal user gets 403 (API-AUTH-013)
- `test_admin_login_checks_all_three_things`: Admin login checks all three things (API-AUTH-012, SEC-AUTHN-003)
- `test_secret_word_ignores_surrounding_spaces_but_not_case`: Secret word ignores surrounding spaces but not case (API-AUTH-012)
- `test_normal_sign_in_is_not_enough_for_an_admin`: Normal sign in is not enough for an admin (API-AUTH-013, SEC-AUTHN-005)
- `test_admin_without_a_secret_word_cannot_use_the_admin_area`: Admin without a secret word cannot use the admin area (SEC-AUTHN-005)
- `test_failed_and_successful_admin_sign_ins_are_logged`: Failed and successful admin sign ins are logged (SEC-LOG-002)
- `test_suspended_admin_cannot_sign_in_on_the_admin_page`: Suspended admin cannot sign in on the admin page (REG-011)
- `test_demoted_admin_loses_the_secret_word`: Demoted admin loses the secret word (SEC-AUTHN-005)
- `test_role_is_in_users_me`: Role is in users me (API-AUTH-015)
- `test_user_cannot_make_themselves_admin`: User cannot make themselves admin (SEC-AUTHZ-003)
- `test_signup_cannot_choose_a_role`: Signup cannot choose a role (SEC-AUTHZ-003)
- `test_overview_shape`: Overview shape (API-ADMIN-004)
- `test_overview_custom_range_validation`: Overview custom range validation (API-ADMIN-004)
- `test_users_list_search_filter_sort_paging`: Users list search filter sort paging (API-ADMIN-001)
- `test_user_detail_and_unknown_user`: User detail and unknown user (API-ADMIN-005)
- `test_actions_are_logged`: Actions are logged (SEC-LOG-002)
- `test_failed_login_for_unknown_email_is_logged_without_the_email`: Failed login for unknown email is logged without the email (SEC-LOG-001, SEC-LOG-002)
- `test_activity_filters`: Activity filters (API-ADMIN-004)
- `test_suspend_blocks_login_ends_sessions_and_can_be_undone`: Suspend blocks login ends sessions and can be undone (REG-011)
- `test_promote_and_demote`: Promote and demote (SEC-AUTHN-005)
- `test_safeguards`: Safeguards (API-ADMIN-002)
- `test_sign_out_everywhere`: Sign out everywhere (SEC-SESS-004, SEC-LOG-002)
- `test_csv_exports`: Csv exports (API-ADMIN-003, SEC-INJ-003)
- `test_admin_sees_what_a_user_made_and_nobody_else_does`: Admin sees what a user made and nobody else does (API-AUTH-012)
- `test_users_list_counts_each_users_ads_and_sorts_by_them`: Users list counts each users ads and sorts by them (API-ADMIN-001)
- `test_suspension_keeps_the_admins_note_and_reactivation_clears_it`: Suspension keeps the admins note and reactivation clears it (REG-011)
- `test_analytics_counts_accounts_ads_engagement_and_hours`: Analytics counts accounts ads engagement and hours (API-ADMIN-001)
- `test_an_admin_message_reaches_one_user_or_everyone_and_the_bell_reads_it`: An admin message reaches one user or everyone and the bell reads it (API-NOTIF-001, API-NOTIF-003)
- `test_only_admins_send_messages_and_nobody_reads_someone_elses`: Only admins send messages and nobody reads someone elses (API-NOTIF-003, API-NOTIF-002)
- `test_admins_are_told_about_a_new_sign_up`: Admins are told about a new sign up (API-NOTIF-004)
- `test_a_problem_report_reaches_the_admin_who_answers_and_the_person_is_told`: A problem report reaches the admin who answers and the person is told (API-REPORT-001)
- `test_reports_are_for_signed_in_people_and_only_admins_read_them`: Reports are for signed in people and only admins read them (API-REPORT-002)
- `test_a_person_can_download_a_backup_of_their_own_data`: A person can download a backup of their own data (API-ADMIN-001)
- `test_deleting_your_account_removes_everything_but_keeps_pictures_others_still_use`: Deleting your account removes everything but keeps pictures others still use (API-ADMIN-001)
- `test_a_backup_can_be_restored_into_another_account`: A backup can be restored into another account (API-ADMIN-001)

</details>

#### `backend/tests/integration/test_ads_api.py`

**What it checks:** Ads saved to the account: drafts with text and picture, user choices, edits redraw and change the hash, approval cancelled by edits, privacy between users, AI rewrite and AI backgrounds (with daily limits), and the check report.

**Tests:** 31 test functions, 36 runs with parameters. **Case IDs:** API-AD-001, API-AD-003, API-AD-002, API-AD-010, API-AD-006, API-AD-011, API-AD-004, SEC-AUTHZ-001, API-AUTH-014, API-AD-008, API-AD-007, API-VER-001, API-VER-003, API-VER-004, API-VER-002, API-AD-012, API-QUOTA-001, API-PROD-003, API-PROD-011, API-APPR-001, REG-002, API-APPR-002, SEC-AUTHZ-004, REG-045, REG-046.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_ads_api.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_ads_api.py::test_an_ad_is_saved_as_a_draft_with_text_and_a_picture" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_an_ad_is_saved_as_a_draft_with_text_and_a_picture`: An ad is saved as a draft with text and a picture (API-AD-001)
- `test_the_user_can_choose_the_size_colours_background_and_words`: The user can choose the size colours background and words (API-AD-001)
- `test_bad_choices_are_refused`: Bad choices are refused (5 cases; API-AD-003)
- `test_a_product_without_a_photo_cannot_make_an_ad`: A product without a photo cannot make an ad (API-AD-002)
- `test_editing_draws_the_ad_again_and_changes_the_hash`: Editing draws the ad again and changes the hash (API-AD-010)
- `test_the_users_own_layout_is_saved_and_drawn`: The users own layout is saved and drawn (API-AD-006)
- `test_the_post_text_is_saved_with_the_ad`: The post text is saved with the ad (API-AD-011)
- `test_an_edit_cancels_an_approval`: An edit cancels an approval (API-AD-004)
- `test_nobody_else_can_see_or_change_the_ad`: Nobody else can see or change the ad (SEC-AUTHZ-001)
- `test_signed_out_visitors_are_turned_away`: Signed out visitors are turned away (API-AUTH-014)
- `test_the_original_photo_can_be_fetched_by_its_owner_only`: The original photo can be fetched by its owner only (SEC-AUTHZ-001)
- `test_rewrite_says_so_when_no_ai_is_available_and_changes_nothing`: Rewrite says so when no ai is available and changes nothing (API-AD-008)
- `test_rewrite_replaces_one_text_labels_it_and_cancels_approval`: Rewrite replaces one text labels it and cancels approval (API-AD-007, API-AD-004)
- `test_resending_the_same_words_does_not_make_them_edited_by_you`: Resending the same words does not make them edited by you (API-AD-010)
- `test_a_clean_ad_is_verified_and_an_edit_makes_the_report_old`: A clean ad is verified and an edit makes the report old (API-VER-001, API-VER-003)
- `test_an_ad_with_an_unsupported_claim_needs_a_fix`: An ad with an unsupported claim needs a fix (API-VER-004)
- `test_a_price_changed_after_the_ad_was_made_is_caught`: A price changed after the ad was made is caught (API-VER-002)
- `test_an_ai_background_is_painted_used_and_private`: An ai background is painted used and private (API-AD-012)
- `test_ai_backgrounds_are_off_without_keys_and_limited_per_day`: Ai backgrounds are off without keys and limited per day (API-QUOTA-001)
- `test_a_failed_ai_try_does_not_use_up_the_daily_limit`: A failed ai try does not use up the daily limit (API-QUOTA-001)
- `test_rude_words_are_refused_in_product_brand_and_ad_text`: Rude words are refused in product brand and ad text (API-PROD-003)
- `test_an_unsuitable_photo_is_refused_and_not_saved`: An unsuitable photo is refused and not saved (API-PROD-011)
- `test_a_photo_that_could_not_be_checked_is_saved_with_a_note`: A photo that could not be checked is saved with a note (API-PROD-011)
- `test_approve_needs_a_current_verified_check`: Approve needs a current verified check (API-APPR-001, REG-002)
- `test_an_ad_whose_check_found_a_problem_cannot_be_approved`: An ad whose check found a problem cannot be approved (API-APPR-001)
- `test_an_edit_after_approval_resets_it`: An edit after approval resets it (API-AD-004)
- `test_download_is_allowed_only_after_approval`: Download is allowed only after approval (API-APPR-002, REG-002)
- `test_a_download_is_written_to_the_activity_log`: A download is written to the activity log (API-APPR-002)
- `test_approval_cannot_be_bypassed`: Approval cannot be bypassed (SEC-AUTHZ-004, REG-002)
- `test_a_hidden_added_text_is_saved_and_not_drawn`: A hidden added text is saved and not drawn (REG-045)
- `test_a_rude_added_text_is_refused_like_a_rude_headline`: A rude added text is refused like a rude headline (REG-046)

</details>

#### `backend/tests/integration/test_ai_smoke.py`

**What it checks:** The scripts/ai_smoke.py live check: it passes when AI wrote the text, fails on basic text or a wrong password, and tidies up what it made.

**Tests:** 4 test functions, 4 runs with parameters. **Case IDs:** REG-001, LINT-ALL-027.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_ai_smoke.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_ai_smoke.py::test_ai_text_passes_and_tidies_up" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_ai_text_passes_and_tidies_up`: Ai text passes and tidies up (REG-001)
- `test_ai_text_that_names_the_brand_passes`: Ai text that names the brand passes (REG-001)
- `test_basic_text_fails`: Basic text fails (REG-001)
- `test_wrong_password_fails_without_creating_anything`: Wrong password fails without creating anything (LINT-ALL-027)

</details>

#### `backend/tests/integration/test_api_foundations.py`

**What it checks:** Request ids on every answer, one error format for every error, hidden causes for unexpected errors, JSON log lines, and AI model names from settings.

**Tests:** 10 test functions, 10 runs with parameters. **Case IDs:** API-BASE-001, API-BASE-002, SEC-ERR-001, API-BASE-003, UT-GEN-015, API-HEALTH-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_api_foundations.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_api_foundations.py::test_every_answer_has_a_request_id" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_every_answer_has_a_request_id`: Every answer has a request id (API-BASE-001)
- `test_a_safe_id_from_the_caller_is_kept_and_an_unsafe_one_replaced`: A safe id from the caller is kept and an unsafe one replaced (API-BASE-001)
- `test_not_found_uses_the_error_format`: Not found uses the error format (API-BASE-002)
- `test_signed_out_and_conflict_keep_their_detail_and_get_a_code`: Signed out and conflict keep their detail and get a code (API-BASE-002)
- `test_validation_errors_are_listed_with_a_code`: Validation errors are listed with a code (API-BASE-002)
- `test_a_route_that_names_its_problem_keeps_that_code`: A route that names its problem keeps that code (API-BASE-002)
- `test_unexpected_error_hides_the_cause_and_is_logged_with_the_id`: Unexpected error hides the cause and is logged with the id (SEC-ERR-001)
- `test_json_log_line_is_valid_json_with_the_request_id`: Json log line is valid json with the request id (API-BASE-003)
- `test_model_names_come_from_settings`: Model names come from settings (UT-GEN-015)
- `test_provider_health_lists_models_but_never_keys`: Provider health lists models but never keys (API-HEALTH-002)

</details>

#### `backend/tests/integration/test_auth_api.py`

**What it checks:** Older auth tests: sign-up normalises the email, duplicates refused, sign-in/out cycle, old tokens stop working, profile updates, password change, user isolation, and CORS for the web app.

**Tests:** 13 test functions, 16 runs with parameters. **Case IDs:** API-AUTH-001, API-AUTH-002, API-AUTH-003, API-AUTH-004, API-AUTH-005, API-AUTH-007, SEC-AUTHN-003, API-AUTH-010, SEC-AUTHZ-003, API-AUTH-014, API-AUTH-009, API-AUTH-015, SEC-HDR-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_auth_api.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_auth_api.py::test_signup_signs_in_and_normalizes_email" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_signup_signs_in_and_normalizes_email`: Signup signs in and normalizes email (API-AUTH-001)
- `test_duplicate_email_conflict_ignores_case`: Duplicate email conflict ignores case (API-AUTH-002)
- `test_signup_validation`: Signup validation (4 cases; API-AUTH-003)
- `test_login_logout_cycle`: Login logout cycle (API-AUTH-004, API-AUTH-005, API-AUTH-007, SEC-AUTHN-003)
- `test_logout_requires_sign_in`: Logout requires sign in (API-AUTH-007)
- `test_old_token_stops_working_after_logout`: Old token stops working after logout (API-AUTH-007)
- `test_profile_update_persists_in_database`: Profile update persists in database (API-AUTH-010)
- `test_profile_partial_update_and_clear`: Profile partial update and clear (API-AUTH-010)
- `test_profile_rejects_bad_values`: Profile rejects bad values (API-AUTH-010, SEC-AUTHZ-003)
- `test_profile_needs_sign_in`: Profile needs sign in (API-AUTH-014)
- `test_change_password`: Change password (API-AUTH-009)
- `test_users_cannot_see_each_other`: Users cannot see each other (API-AUTH-015)
- `test_cors_allows_the_frontend_with_cookies`: Cors allows the frontend with cookies (SEC-HDR-002)

</details>

#### `backend/tests/integration/test_backgrounds.py`

**What it checks:** The background service: library, painter, drawing; the daily allowance; what is stored.

**Tests:** 6 test functions. **Case IDs:** none yet (proposed: IT-BG-001..004).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_backgrounds.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_backgrounds.py::test_the_library_comes_first_then_the_painter_and_a_plain_wish_is_drawn" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_library_comes_first_then_the_painter_and_a_plain_wish_is_drawn`: The library comes first then the painter and a plain wish is drawn
- `test_the_real_library_serves_a_plain_brief_without_any_ai`: The real library serves a plain brief without any ai
- `test_without_a_painting_that_is_known_to_have_no_text_the_app_draws`: Without a painting that is known to have no text the app draws
- `test_a_painter_that_fails_costs_nothing_and_its_secrets_stay_out_of_the_log`: A painter that fails costs nothing and its secrets stay out of the log
- `test_painted_and_drawn_backgrounds_are_stored_as_backgrounds`: Painted and drawn backgrounds are stored as backgrounds
- `test_a_painting_with_text_is_not_kept`: A painting with text is not kept

</details>

#### `backend/tests/integration/test_big_photo_check.py`

**What it checks:** The scripts/big_photo_check.py live check: a 16 MP photo is uploaded, an ad made and edited 5 times, and a failed step stops the script.

**Tests:** 3 test functions, 3 runs with parameters. **Case IDs:** REG-003, LINT-ALL-027.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_big_photo_check.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_big_photo_check.py::test_the_photo_is_a_16_megapixel_jpeg_of_several_mb" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_photo_is_a_16_megapixel_jpeg_of_several_mb`: The photo is a 16 megapixel jpeg of several mb (REG-003)
- `test_a_big_photo_survives_upload_create_and_five_edits`: A big photo survives upload create and five edits (REG-003)
- `test_a_failed_step_stops_and_fails`: A failed step stops and fails (LINT-ALL-027)

</details>

#### `backend/tests/integration/test_bootstrap_admin.py`

**What it checks:** The first admin comes from private settings: created once, updated on re-run, can promote an existing user, and nothing happens when settings are missing.

**Tests:** 4 test functions, 6 runs with parameters. **Case IDs:** IT-ADMIN-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_bootstrap_admin.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_bootstrap_admin.py::test_creates_an_admin" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_creates_an_admin`: Creates an admin (IT-ADMIN-001)
- `test_running_again_updates_and_does_not_duplicate`: Running again updates and does not duplicate (IT-ADMIN-001)
- `test_promotes_an_existing_user`: Promotes an existing user (IT-ADMIN-001)
- `test_missing_or_short_settings_do_nothing`: Missing or short settings do nothing (3 cases; IT-ADMIN-001)

</details>

#### `backend/tests/integration/test_ai_provider_usage.py`

**What it checks:** The AI router's daily budgets in the database: after a restart, with parallel calls, and when they cannot be counted.

**Tests:** 9 test functions. **Case IDs:** none yet (proposed: IT-QUOTA-002..005, IT-DB-019).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_ai_provider_usage.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_ai_provider_usage.py::test_a_budget_survives_a_restart" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_budget_survives_a_restart`: A budget survives a restart
- `test_the_app_builds_its_router_on_the_database`: The app builds its router on the database
- `test_twenty_calls_from_two_copies_get_exactly_the_five_there_are`: Twenty calls from two copies get exactly the five there are
- `test_each_day_and_each_provider_has_its_own_count`: Each day and each provider has its own count
- `test_a_budget_of_nothing_counts_nothing`: A budget of nothing counts nothing
- `test_a_call_is_counted_before_it_is_made_and_holds_no_transaction`: A call is counted before it is made and holds no transaction
- `test_when_calls_cannot_be_counted_no_ai_is_asked_and_the_basic_text_is_used`: When calls cannot be counted no ai is asked and the basic text is used
- `test_the_database_refuses_a_count_below_zero`: The database refuses a count below zero
- `test_the_table_comes_goes_and_comes_back`: The table comes goes and comes back

</details>

#### `backend/tests/integration/test_brand_profile_storage.py`

**What it checks:** The brand profile in the database: its rules, migration 0054 both ways, and the profile in a backup.

**Tests:** 5 test functions. **Case IDs:** none yet (proposed: IT-DB-012..014).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_brand_profile_storage.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_brand_profile_storage.py::test_the_database_refuses_a_number_that_is_not_international" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_database_refuses_a_number_that_is_not_international`: The database refuses a number that is not international
- `test_a_changed_list_is_a_change_of_the_brand`: A changed list is a change of the brand
- `test_the_migration_keeps_brands_and_their_rules_both_ways`: The migration keeps brands and their rules both ways
- `test_a_backup_brings_the_profile_back`: A backup brings the profile back
- `test_a_damaged_or_older_backup_keeps_what_is_right`: A damaged or older backup keeps what is right

</details>

#### `backend/tests/integration/test_brief_storage.py`

**What it checks:** Audiences and briefs in the database: its rules, migration 0055 both ways, the backup and deleting an account.

**Tests:** 6 test functions. **Case IDs:** none yet (proposed: IT-DB-015..018).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_brief_storage.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_brief_storage.py::test_the_database_refuses_what_makes_no_sense" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_database_refuses_what_makes_no_sense`: The database refuses what makes no sense
- `test_the_migration_goes_down_and_up_and_keeps_the_audit_log`: The migration goes down and up and keeps the audit log
- `test_a_backup_brings_audiences_and_briefs_back`: A backup brings audiences and briefs back
- `test_an_offer_that_is_over_comes_back_too`: An offer that is over comes back too
- `test_damaged_entries_of_a_backup_are_left_out`: Damaged entries of a backup are left out
- `test_deleting_the_account_takes_them_along_and_the_log_names_them`: Deleting the account takes them along and the log names them

</details>

#### `backend/tests/integration/test_demo_seed.py`

**What it checks:** The public demo accounts: three users and a suspended one, history to show, safe to run again, no public demo admin.

**Tests:** 5 test functions, 5 runs with parameters. **Case IDs:** IT-DEMO-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_demo_seed.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_demo_seed.py::test_creates_three_users_and_a_suspended_user_but_no_admin" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_creates_three_users_and_a_suspended_user_but_no_admin`: Creates three users and a suspended user but no admin (IT-DEMO-001)
- `test_running_it_again_adds_nothing`: Running it again adds nothing (IT-DEMO-001)
- `test_there_is_history_to_show`: There is history to show (IT-DEMO-001)
- `test_an_existing_account_is_left_alone`: An existing account is left alone (IT-DEMO-001)
- `test_an_old_public_demo_admin_is_switched_off`: An old public demo admin is switched off (IT-DEMO-001)

</details>

#### `backend/tests/integration/test_migrations_post_platforms.py`

**What it checks:** Migration 0058: the post texts take Instagram, up, down and up again.

**Tests:** 1 test function. **Case IDs:** IT-DB-003.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_migrations_post_platforms.py -v
```

<details><summary>Every test in this file</summary>

- `test_the_post_platforms_grow_shrink_and_grow`: The post platforms grow shrink and grow (IT-DB-003)

</details>

#### `backend/tests/integration/test_design_specs.py`

**What it checks:** Stored designs: planning a brief, links and workspaces, the backup, and migration 0057.

**Tests:** 5 test functions. **Case IDs:** none yet (proposed: IT-PLAN-001..005).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_design_specs.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_design_specs.py::test_a_plan_is_stored_with_what_it_was_made_from" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_plan_is_stored_with_what_it_was_made_from`: A plan is stored with what it was made from
- `test_a_foreign_an_archived_and_an_unready_brief_are_not_planned`: A foreign an archived and an unready brief are not planned
- `test_the_database_keeps_designs_with_their_brief_and_their_workspace`: The database keeps designs with their brief and their workspace
- `test_a_backup_brings_designs_back_and_leaves_out_damaged_ones`: A backup brings designs back and leaves out damaged ones
- `test_the_migration_goes_up_down_and_up`: The migration goes up down and up

</details>

#### `backend/tests/integration/test_email_verification.py`

**What it checks:** The older email-code flow for signed-in users: no confirmation without email set up, wrong codes and lockout, expiry, resend wait, and sign-up still works when the email cannot be sent.

**Tests:** 6 test functions, 6 runs with parameters. **Case IDs:** API-EMAIL-012, API-EMAIL-003, API-EMAIL-005, API-EMAIL-007, SEC-EMAIL-001, API-EMAIL-008, API-EMAIL-009.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_email_verification.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_email_verification.py::test_without_email_set_up_nobody_is_asked_to_confirm" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_without_email_set_up_nobody_is_asked_to_confirm`: Without email set up nobody is asked to confirm (API-EMAIL-012)
- `test_signup_emails_a_code_and_the_right_code_confirms`: Signup emails a code and the right code confirms (API-EMAIL-003, API-EMAIL-005)
- `test_a_wrong_code_is_refused_and_five_wrong_tries_kill_the_code`: A wrong code is refused and five wrong tries kill the code (API-EMAIL-007, SEC-EMAIL-001)
- `test_the_code_expires_and_resends_wait_a_minute`: The code expires and resends wait a minute (API-EMAIL-008, API-EMAIL-009)
- `test_a_code_must_be_six_digits_and_you_must_be_signed_in`: A code must be six digits and you must be signed in (API-EMAIL-005)
- `test_if_the_email_cannot_be_sent_sign_up_still_works_and_send_again_says_so`: If the email cannot be sent sign up still works and send again says so (API-EMAIL-012)

</details>

#### `backend/tests/integration/test_health.py`

**What it checks:** The /health route answers OK, and the database health check answers OK.

**Tests:** 2 test functions, 2 runs with parameters. **Case IDs:** API-HEALTH-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_health.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_health.py::test_health_ok" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_health_ok`: Health ok (API-HEALTH-001)
- `test_health_db_ok`: Health db ok (API-HEALTH-001)

</details>

#### `backend/tests/integration/test_infrastructure_db_mail_idp.py`

**What it checks:** The test tools themselves: each test's database writes are rolled back, the mail sink and its test-only route, production refusing the sink, and the fake Google-style sign-in provider.

**Tests:** 8 test functions, 9 runs with parameters. **Case IDs:** IT-INFRA-002, IT-INFRA-005, SEC-AUTHZ-006, IT-INFRA-007, REG-010.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_infrastructure_db_mail_idp.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_infrastructure_db_mail_idp.py::test_a_writes_a_user_and_commits" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_writes_a_user_and_commits`: A writes a user and commits (IT-INFRA-002)
- `test_b_sees_nothing_of_test_a`: B sees nothing of test a (IT-INFRA-002)
- `test_the_app_shares_the_rolled_back_session`: The app shares the rolled back session (IT-INFRA-002)
- `test_mail_sink_keeps_messages_and_the_test_route_returns_the_latest`: Mail sink keeps messages and the test route returns the latest (IT-INFRA-005)
- `test_the_mail_route_does_not_exist_outside_test`: The mail route does not exist outside test (2 cases; IT-INFRA-005, SEC-AUTHZ-006)
- `test_production_refuses_the_mail_sink`: Production refuses the mail sink (IT-INFRA-005)
- `test_fake_identity_provider_full_exchange_over_http`: Fake identity provider full exchange over http (IT-INFRA-007)
- `test_app_client_keeps_the_outer_transaction_open`: App client keeps the outer transaction open (IT-INFRA-002, REG-010)

</details>

#### `backend/tests/integration/test_cutouts.py`

**What it checks:** A photo without its background: kept next to the photo, switched on and off on an ad, checked, backed up, and its migration.

**Tests:** 10 test functions. **Case IDs:** none yet (proposed: IT-CUT-001..006, IT-DB-022).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_cutouts.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_cutouts.py::test_a_cutout_is_kept_next_to_the_photo_which_never_changes" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_cutout_is_kept_next_to_the_photo_which_never_changes`: A cutout is kept next to the photo which never changes
- `test_what_cannot_be_used_is_refused`: What cannot be used is refused
- `test_a_new_photo_or_cutout_takes_the_place_of_the_old_one`: A new photo or cutout takes the place of the old one
- `test_an_ad_shows_the_cutout_when_asked_and_can_go_back`: An ad shows the cutout when asked and can go back
- `test_an_ad_whose_photo_or_cutout_was_changed_is_told`: An ad whose photo or cutout was changed is told
- `test_suggestions_use_the_cutout_the_seller_kept`: Suggestions use the cutout the seller kept
- `test_a_backup_brings_the_cutout_back_and_leaves_out_a_forged_one`: A backup brings the cutout back and leaves out a forged one
- `test_the_photo_can_be_read_through_the_app_for_the_page_that_cuts_it`: The photo can be read through the app for the page that cuts it
- `test_the_page_may_run_webassembly_only_when_the_build_has_some`: The page may run webassembly only when the build has some
- `test_the_migration_goes_up_down_and_up`: The migration goes up down and up

</details>

#### `backend/tests/integration/test_variants.py`

**What it checks:** Three ads for a brief: made in one job, picked as version 1, thrown away after a day, their events, checks, backup and table.

**Tests:** 22 test functions. **Case IDs:** none yet (proposed: IT-VAR-001..008, IT-DB-021).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_variants.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_variants.py::test_one_job_makes_three_different_ads_with_their_reasons" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_one_job_makes_three_different_ads_with_their_reasons`: One job makes three different ads with their reasons
- `test_the_request_itself_can_make_them_too`: The request itself can make them too
- `test_a_reason_about_another_background_than_the_real_one_is_left_out`: A reason about another background than the real one is left out
- `test_no_transaction_is_open_while_an_ad_is_drawn`: No transaction is open while an ad is drawn
- `test_a_pick_is_version_one_of_a_new_ad_with_its_design`: A pick is version one of a new ad with its design
- `test_the_same_pick_twice_is_the_same_ad_and_another_one_is_another_ad`: The same pick twice is the same ad and another one is another ad
- `test_later_versions_keep_the_design_and_a_picked_ad_can_be_approved`: Later versions keep the design and a picked ad can be approved
- `test_unknown_foreign_and_old_suggestions_are_not_found`: Unknown foreign and old suggestions are not found
- `test_an_archived_brief_and_a_product_without_a_price_get_no_suggestions`: An archived brief and a product without a price get no suggestions
- `test_a_day_has_a_limit`: A day has a limit
- `test_picks_and_regenerations_are_recorded`: Picks and regenerations are recorded
- `test_an_event_is_about_an_ad_or_a_brief`: An event is about an ad or a brief
- `test_after_a_day_only_what_was_picked_is_left`: After a day only what was picked is left
- `test_a_picture_that_a_suggestion_shows_is_no_leftover`: A picture that a suggestion shows is no leftover
- `test_the_worker_discards_once_a_day`: The worker discards once a day
- `test_the_offer_of_the_brief_supports_the_words_of_its_ad`: The offer of the brief supports the words of its ad
- `test_a_changed_contact_is_found`: A changed contact is found
- `test_an_ad_says_how_it_was_designed`: An ad says how it was designed
- `test_the_badge_and_the_contact_can_be_moved_but_not_written`: The badge and the contact can be moved but not written
- `test_a_backup_keeps_the_link_from_an_ad_to_its_design`: A backup keeps the link from an ad to its design
- `test_the_database_keeps_suggestions_in_their_workspace`: The database keeps suggestions in their workspace
- `test_the_migration_goes_up_down_and_up`: The migration goes up down and up

</details>

#### `backend/tests/integration/test_library_fill.py`

**What it checks:** The nightly job that fills the library of backgrounds: themes, budgets, what is not kept, when it stops and runs, how ads use the pictures, and the clean-up.

**Tests:** 23 test functions. **Case IDs:** none yet (proposed: IT-LIB-001..008, IT-DB-020).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_library_fill.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_library_fill.py::test_a_night_adds_tagged_pictures_until_the_free_paintings_are_used" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_night_adds_tagged_pictures_until_the_free_paintings_are_used`: A night adds tagged pictures until the free paintings are used
- `test_the_emptiest_themes_come_first_and_a_full_library_costs_nothing`: The emptiest themes come first and a full library costs nothing
- `test_paintings_of_sellers_count_and_some_are_left_for_them`: Paintings of sellers count and some are left for them
- `test_nothing_is_painted_when_the_texts_used_the_budget`: Nothing is painted when the texts used the budget
- `test_a_picture_with_writing_is_not_kept`: A picture with writing is not kept
- `test_when_nobody_can_look_the_night_ends_after_one_picture`: When nobody can look the night ends after one picture
- `test_a_picture_in_other_colours_is_dropped_before_an_ai_looks_at_it`: A picture in other colours is dropped before an ai looks at it
- `test_the_same_picture_again_is_dropped`: The same picture again is dropped
- `test_a_theme_that_keeps_failing_is_left_for_another_night`: A theme that keeps failing is left for another night
- `test_a_painter_that_fails_ends_the_night_without_secrets_in_the_log`: A painter that fails ends the night without secrets in the log
- `test_a_person_who_waits_ends_the_night`: A person who waits ends the night
- `test_the_next_day_is_not_touched`: The next day is not touched
- `test_it_is_queued_once_a_day_and_only_in_the_evening`: It is queued once a day and only in the evening
- `test_it_is_off_by_a_setting_and_without_keys`: It is off by a setting and without keys
- `test_the_worker_runs_it_and_gives_other_jobs_on`: The worker runs it and gives other jobs on
- `test_ads_get_pictures_of_the_library_and_never_one_twice`: Ads get pictures of the library and never one twice
- `test_a_picture_that_was_taken_out_is_not_used_and_makes_room`: A picture that was taken out is not used and makes room
- `test_the_clean_up_leaves_the_library_and_takes_what_was_taken_out`: The clean up leaves the library and takes what was taken out
- `test_a_painting_for_a_plan_is_counted_for_the_site`: A painting for a plan is counted for the site
- `test_a_background_painted_in_the_editor_is_counted_for_the_site`: A background painted in the editor is counted for the site
- `test_a_picture_is_for_one_look_or_one_occasion`: A picture is for one look or one occasion
- `test_the_repository_hands_out_what_the_matching_needs`: The repository hands out what the matching needs
- `test_the_table_comes_goes_and_comes_back`: The table comes goes and comes back

</details>

#### `backend/tests/integration/test_migrations.py`

**What it checks:** Database migrations build exactly the schema the models describe, upgrade and downgrade cleanly, and keep old data (brands, users, sessions, stored files, one-time codes).

**Tests:** 7 test functions, 14 runs with parameters. **Case IDs:** IT-DB-001, LINT-DB-012, LINT-DB-013, IT-DB-003.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_migrations.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_migrations.py::test_upgrade_matches_models_and_downgrades" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_upgrade_matches_models_and_downgrades`: Upgrade matches models and downgrades (2 cases; IT-DB-001, LINT-DB-012, LINT-DB-013)
- `test_old_brands_are_given_to_the_oldest_user`: Old brands are given to the oldest user (2 cases; IT-DB-003)
- `test_old_brands_without_any_user_stop_the_migration`: Old brands without any user stop the migration (2 cases; IT-DB-003)
- `test_0004_adds_secret_word_columns_and_unverifies_old_sessions`: 0004 adds secret word columns and unverifies old sessions (2 cases; IT-DB-003)
- `test_0003_keeps_existing_users_and_logs_their_signup`: 0003 keeps existing users and logs their signup (2 cases; IT-DB-003)
- `test_0005_adds_and_removes_the_stored_files_table`: 0005 adds and removes the stored files table (2 cases; IT-DB-003)
- `test_0009_adds_and_removes_the_one_time_codes_table_and_upgrades_again`: 0009 adds and removes the one time codes table and upgrades again (2 cases; IT-DB-001)

</details>

#### `backend/tests/integration/test_models.py`

**What it checks:** The database models: ad defaults and links, products with ads cannot be hard-deleted, approval invalidated by changes, and check-report rules (worst result wins).

**Tests:** 8 test functions, 8 runs with parameters. **Case IDs:** IT-DB-010, UT-VER-004.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_models.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_models.py::test_ad_defaults_and_relationships" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_ad_defaults_and_relationships`: Ad defaults and relationships (IT-DB-010)
- `test_product_with_ads_cannot_be_hard_deleted`: Product with ads cannot be hard deleted (IT-DB-010)
- `test_approval_is_invalidated_when_ad_changes`: Approval is invalidated when ad changes (IT-DB-010)
- `test_unapproved_ad_has_no_valid_approval`: Unapproved ad has no valid approval (IT-DB-010)
- `test_report_with_no_checks_is_cannot_verify`: Report with no checks is cannot verify (UT-VER-004)
- `test_overall_result_worst_wins`: Overall result worst wins (UT-VER-004)
- `test_deleting_ad_deletes_its_reports_and_checks`: Deleting ad deletes its reports and checks
- `test_all_tables_registered`: All tables registered (IT-DB-010)

</details>

#### `backend/tests/integration/test_library_look_again.py`

**What it checks:** Older pictures of the library are looked at again before ads get them; migration 0069.

**Tests:** 6 test functions. **Case IDs:** none yet (proposed: IT-LIB-009, IT-DB-029).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_library_look_again.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_library_look_again.py::test_a_new_picture_needs_no_second_look" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_new_picture_needs_no_second_look`: A new picture needs no second look
- `test_an_older_picture_is_used_again_after_a_clear_look`: An older picture is used again after a clear look
- `test_an_older_picture_with_objects_is_taken_out`: An older picture with objects is taken out
- `test_when_nobody_can_look_the_older_pictures_wait`: When nobody can look the older pictures wait
- `test_the_second_look_leaves_calls_for_people`: The second look leaves calls for people
- `test_the_column_comes_goes_and_comes_back`: The column comes goes and comes back

</details>

#### `backend/tests/integration/test_notification_words.py`

**What it checks:** Migration 0068: the words of notifications.

**Tests:** 1 test function. **Case IDs:** none yet (proposed: IT-DB-028).

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_notification_words.py -v
```

<details><summary>Every test in this file</summary>

- `test_the_columns_come_empty_and_go_without_the_texts`: The columns come empty and go without the texts

</details>

#### `backend/tests/integration/test_ownership.py`

**What it checks:** One user can never see or change another user's brands and products.

**Tests:** 8 test functions, 13 runs with parameters. **Case IDs:** API-AUTH-014, SEC-AUTHZ-001, SEC-AUTHZ-003, API-BRAND-002, API-AUTH-007.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_ownership.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_ownership.py::test_everything_needs_sign_in" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_everything_needs_sign_in`: Everything needs sign in (6 cases; API-AUTH-014)
- `test_lists_only_show_your_own_data`: Lists only show your own data (SEC-AUTHZ-001)
- `test_other_users_brand_is_not_found`: Other users brand is not found (SEC-AUTHZ-001)
- `test_other_users_product_is_not_found`: Other users product is not found (SEC-AUTHZ-001)
- `test_cannot_add_a_product_to_someone_elses_brand`: Cannot add a product to someone elses brand (SEC-AUTHZ-001, SEC-AUTHZ-003)
- `test_product_filter_by_foreign_brand_returns_nothing`: Product filter by foreign brand returns nothing (SEC-AUTHZ-001)
- `test_two_users_can_use_the_same_brand_name`: Two users can use the same brand name (API-BRAND-002)
- `test_signing_out_closes_brands_too`: Signing out closes brands too (API-AUTH-007)

</details>

#### `backend/tests/integration/test_profiles_api.py`

**What it checks:** Brands and products in detail: colour and price normalisation, validation, archive and restore, logo and product photo uploads, duplicate photos, readiness, and AI copy generation.

**Tests:** 34 test functions, 36 runs with parameters. **Case IDs:** API-BRAND-001, API-BRAND-005, API-BRAND-002, API-BRAND-003, API-BRAND-004, SEC-UPL-001, API-PROD-001, API-PROD-002, API-PROD-009, SEC-AUTHZ-003, API-PROD-004, API-PROD-005, API-PROD-006, API-PROD-008, API-PROD-007, API-PROD-010, API-AUTH-011, UT-IMG-006.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_profiles_api.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_profiles_api.py::test_brand_create_normalizes_colors" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_brand_create_normalizes_colors`: Brand create normalizes colors (API-BRAND-001)
- `test_brand_validation_error_is_422`: Brand validation error is 422 (API-BRAND-005)
- `test_duplicate_brand_name_is_rejected_case_insensitively`: Duplicate brand name is rejected case insensitively (API-BRAND-002)
- `test_brand_update_and_get`: Brand update and get (API-BRAND-005)
- `test_brand_archive_hides_from_list_and_blocks_edits_until_restored`: Brand archive hides from list and blocks edits until restored (API-BRAND-003)
- `test_brand_cannot_be_deleted`: Brand cannot be deleted (API-BRAND-005)
- `test_logo_upload_stores_original_and_accepts_small_logos`: Logo upload stores original and accepts small logos (API-BRAND-004)
- `test_logo_upload_rejects_non_images`: Logo upload rejects non images (SEC-UPL-001)
- `test_product_price_and_unit_are_normalized`: Product price and unit are normalized (API-PROD-001)
- `test_product_currency_conflict_is_422`: Product currency conflict is 422 (API-PROD-002)
- `test_product_rejects_ambiguous_or_inexact_price`: Product rejects ambiguous or inexact price (3 cases; API-PROD-002)
- `test_incomplete_product_can_be_saved`: Incomplete product can be saved (API-PROD-009)
- `test_product_needs_an_existing_active_brand`: Product needs an existing active brand (API-PROD-009)
- `test_duplicate_product_name_within_a_brand_is_rejected`: Duplicate product name within a brand is rejected (API-PROD-009)
- `test_product_update_changes_only_sent_fields`: Product update changes only sent fields (API-PROD-009)
- `test_product_cannot_change_brand_or_be_deleted`: Product cannot change brand or be deleted (SEC-AUTHZ-003)
- `test_product_archive_and_restore`: Product archive and restore (API-PROD-009)
- `test_product_image_upload_keeps_original_and_hash`: Product image upload keeps original and hash (API-PROD-004)
- `test_small_product_image_is_accepted_with_a_warning`: Small product image is accepted with a warning (UT-IMG-006)
- `test_bad_uploads_are_rejected`: Bad uploads are rejected (SEC-UPL-001)
- `test_same_photo_on_another_product_in_the_brand_is_flagged`: Same photo on another product in the brand is flagged (API-PROD-005)
- `test_readiness_reports_what_blocks_generation_and_rendering`: Readiness reports what blocks generation and rendering (API-PROD-006)
- `test_readiness_flags_prompt_injection_in_description`: Readiness flags prompt injection in description (API-PROD-006)
- `test_readiness_blocks_when_brand_is_archived`: Readiness blocks when brand is archived (API-PROD-006)
- `test_readiness_for_unknown_product_is_404`: Readiness for unknown product is 404 (API-PROD-009)
- `test_key_features_round_trip`: Key features round trip (API-PROD-001)
- `test_generate_copy_falls_back_to_basic_text_without_api_keys`: Generate copy falls back to basic text without api keys (API-PROD-008)
- `test_generate_copy_uses_a_provider_when_the_text_is_grounded`: Generate copy uses a provider when the text is grounded (API-PROD-007)
- `test_generate_copy_rejects_invented_price_and_falls_back`: Generate copy rejects invented price and falls back (API-PROD-007)
- `test_generate_copy_is_blocked_when_the_product_is_not_ready`: Generate copy is blocked when the product is not ready (API-PROD-010)
- `test_generate_copy_rejects_unknown_language_and_unknown_product`: Generate copy rejects unknown language and unknown product (API-PROD-010)
- `test_a_profile_photo_is_saved_shown_and_removed`: A profile photo is saved shown and removed (API-AUTH-011)
- `test_a_bad_profile_photo_is_refused`: A bad profile photo is refused (API-AUTH-011)
- `test_generate_copy_with_the_fake_ai_is_grounded_and_saves_nothing`: Generate copy with the fake ai is grounded and saves nothing (API-PROD-007)

</details>

#### `backend/tests/integration/test_regressions.py`

**What it checks:** Regression tests for past bugs: big photo memory use, AI background quota after a restart, duplicate brand names in the database, and the ad list query count.

**Tests:** 4 test functions, 4 runs with parameters. **Case IDs:** REG-003, REG-005, API-QUOTA-001, REG-006, IT-DB-004, REG-007, IT-REPO-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_regressions.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_regressions.py::test_a_16_megapixel_photo_and_five_edits_stay_within_150_mb" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_a_16_megapixel_photo_and_five_edits_stay_within_150_mb`: A 16 megapixel photo and five edits stay within 150 mb (REG-003)
- `test_the_ai_background_quota_survives_a_restart`: The ai background quota survives a restart (REG-005, API-QUOTA-001)
- `test_the_database_refuses_a_second_brand_with_the_same_name`: The database refuses a second brand with the same name (REG-006, IT-DB-004)
- `test_the_ad_list_needs_at_most_three_statements`: The ad list needs at most three statements (REG-007, IT-REPO-001)

</details>

#### `backend/tests/integration/test_serving_pages.py`

**What it checks:** API routes win over pages, unknown paths get the standard error body, and other repository files are never served.

**Tests:** 3 test functions, 3 runs with parameters. **Case IDs:** IT-WEB-001, API-BASE-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_serving_pages.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_serving_pages.py::test_api_routes_still_win_over_the_pages" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_api_routes_still_win_over_the_pages`: Api routes still win over the pages (IT-WEB-001)
- `test_an_unknown_path_still_gets_the_standard_error_body`: An unknown path still gets the standard error body (API-BASE-002)
- `test_other_files_in_the_repository_are_not_served`: Other files in the repository are not served (IT-WEB-001)

</details>

#### `backend/tests/integration/test_serving_web.py`

**What it checks:** The built React app is served at /, page routes get index.html, addresses under /next/ from before the app moved lead to the same page of this site and never to another one, assets are cached for a year, big answers are compressed, the runtime and model of the cutout are sent as the build compressed them, and every picture the app points at exists.

**Tests:** 15 test functions. **Case IDs:** IT-WEB-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/integration/test_serving_web.py -v
.venv/bin/python -m pytest "backend/tests/integration/test_serving_web.py::test_the_app_is_served_at_the_root" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_the_app_is_served_at_the_root`: The app is served at the root (IT-WEB-001)
- `test_a_page_route_gets_index_html_so_the_router_can_handle_it`: A page route gets index html so the router can handle it (IT-WEB-001)
- `test_assets_are_served_and_missing_assets_are_404`: Assets are served and missing assets are 404 (IT-WEB-001)
- `test_an_address_from_before_the_app_moved_leads_to_the_same_page_of_this_site`: An address from before the app moved leads to the same page of this site (IT-WEB-001)
- `test_an_address_from_before_the_app_moved_never_leads_to_another_site`: An address from before the app moved never leads to another site (IT-WEB-001)
- `test_an_address_the_server_does_not_have_is_an_error_not_a_page`: An address the server does not have is an error not a page (IT-WEB-001)
- `test_the_api_still_works_beside_the_app`: The api still works beside the app (IT-WEB-001)
- `test_without_a_build_there_are_no_pages_and_no_redirects`: Without a build there are no pages and no redirects (IT-WEB-001)
- `test_hashed_assets_are_cached_for_a_year_and_the_page_is_always_checked`: Hashed assets are cached for a year and the page is always checked (IT-WEB-001)
- `test_big_text_answers_are_compressed`: Big text answers are compressed (IT-WEB-001)
- `test_every_picture_the_app_points_at_is_in_the_public_folder`: Every picture the app points at is in the public folder (IT-WEB-001)
- `test_the_manifest_has_its_own_type_so_browsers_offer_to_install_the_app`: The manifest has its own type so browsers offer to install the app (IT-WEB-001)
- `test_the_big_files_of_the_cutout_are_sent_as_the_build_compressed_them`: The big files of the cutout are sent as the build compressed them (IT-WEB-001)
- `test_a_big_file_without_a_compressed_copy_is_still_sent`: A big file without a compressed copy is still sent (IT-WEB-001)
- `test_the_language_files_of_the_reader_are_sent_as_the_build_compressed_them`: The language files of the reader are sent as the build compressed them (IT-WEB-001)

</details>

### 4.4 Backend tests for the helper scripts (`backend/tests/*.py`)

Checks on the local start-up helpers.

#### `backend/tests/test_admin_creds.py`

**What it checks:** The local admin login is made randomly once and never written into the repository.

**Tests:** 3 test functions, 3 runs with parameters. **Case IDs:** LINT-ALL-026.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/test_admin_creds.py -v
.venv/bin/python -m pytest "backend/tests/test_admin_creds.py::test_ensure_makes_random_values_once" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_ensure_makes_random_values_once`: Ensure makes random values once (LINT-ALL-026)
- `test_old_published_login_is_replaced`: Old published login is replaced (LINT-ALL-026)
- `test_old_login_text_is_not_in_the_repository`: Old login text is not in the repository (LINT-ALL-026)

</details>

#### `backend/tests/test_free_port.py`

**What it checks:** scripts/free_port.py stops only AdBanao's own servers and leaves other programs running.

**Tests:** 3 test functions, 3 runs with parameters. **Case IDs:** LINT-ALL-026.

**Run it by hand:**

```bash
.venv/bin/python -m pytest backend/tests/test_free_port.py -v
.venv/bin/python -m pytest "backend/tests/test_free_port.py::test_recognises_our_servers_only" -v   # one test
```

<details><summary>Every test in this file</summary>

- `test_recognises_our_servers_only`: Recognises our servers only (LINT-ALL-026)
- `test_a_foreign_program_is_left_running`: A foreign program is left running (LINT-ALL-026)
- `test_our_own_server_is_stopped`: Our own server is stopped (LINT-ALL-026)

</details>

### 4.5 Web unit tests (Vitest, `web/src/**/*.test.ts(x)`)

React components and browser-side helpers, run in jsdom. Install once with `cd web && npm ci`.

#### `web/src/shared/api/client.test.ts`

**What it checks:** The web API client: calls under /api/v1, JSON bodies, 204 answers, and error bodies turned into ApiError with the request id.

**Tests:** 6. **Case IDs:** UT-WEB-040, UT-WEB-002.

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/api/client.test.ts
npx vitest run src/shared/api/client.test.ts -t "calls the API under /api/v1 and returns "   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- api: [UT-WEB-040] calls the API under /api/v1 and returns the JSON body
- api: [UT-WEB-040] sends JSON bodies with a JSON content type
- api: [UT-WEB-040] returns undefined for 204 No Content
- api: [UT-WEB-002] turns the standard error body into an ApiError with the request id
- api: [UT-WEB-002] reads the message from an error detail object
- api: [UT-WEB-002] still gives an error when the body is not JSON

</details>

#### `web/src/features/profile/components/AccountData.test.tsx`

**What it checks:** Your data on the Profile page: deleting the account needs the password and a tick, the backup downloads, and a chosen backup file is restored or its refusal explained.

**Tests:** 4. **Case IDs:** UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/profile/components/AccountData.test.tsx
npx vitest run src/features/profile/components/AccountData.test.tsx -t "asks for the password and a tick before "   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- your data and account: [UT-WEB-003] asks for the password and a tick before it will delete, and shows a wrong password
- your data and account: [UT-WEB-003] downloads the backup file
- your data and account: [UT-WEB-003] sends a chosen backup file and says what came back
- your data and account: [UT-WEB-003] shows the reason when a file is refused

</details>

#### `web/src/features/profile/components/NotificationBell.test.tsx`

**What it checks:** The notification bell: unread count, messages shown as plain text with icons, the full announcement in an overlay, mark one or all read, and quiet when the server is down.

**Tests:** 4. **Case IDs:** UT-WEB-045, UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/profile/components/NotificationBell.test.tsx
npx vitest run src/features/profile/components/NotificationBell.test.tsx -t "shows the unread count, lists the messag"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the notification bell: [UT-WEB-045, UT-WEB-003] shows the unread count, lists the messages with an icon, as plain text and marks one read
- the notification bell: [UT-WEB-045, UT-WEB-003] opens the whole announcement in an overlay and closes it
- the notification bell: [UT-WEB-045, UT-WEB-003] marks everything read and hides the count
- the notification bell: [UT-WEB-045, UT-WEB-003] stays quiet when the server cannot be reached

</details>

#### `web/src/features/editor/components/ReportIssue.test.tsx`

**What it checks:** Report a problem: the form asks for a few words, sends the report, says thank you, and shows the server's message on a refusal.

**Tests:** 2. **Case IDs:** UT-WEB-046, UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/components/ReportIssue.test.tsx
npx vitest run src/features/editor/components/ReportIssue.test.tsx -t "opens a form, asks for a few words, send"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- report a problem: [UT-WEB-046, UT-WEB-003] opens a form, asks for a few words, sends the report and says thank you
- report a problem: [UT-WEB-046, UT-WEB-003] shows the server's reason when the report is refused

</details>

#### `web/src/features/editor/adsApi.test.ts`

**What it checks:** Brand, product and ad calls from the Create page: reuse a brand by name, update a product instead of duplicating, send only changed fields, and friendly error messages.

**Tests:** 21. **Case IDs:** UT-WEB-002.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/adsApi.test.ts
npx vitest run src/features/editor/adsApi.test.ts -t "reuses a brand with the same name in any"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- brand and product: reuses a brand with the same name in any capitalisation
- brand and product: makes the brand when it is new, and never reuses an archived one
- brand and product: creates a new product, sending empty optional boxes as null
- brand and product: updates the product of the same name instead of making a second one
- ads: asks the server for the ad with the user's choices and nothing else
- ads: sends only the changed fields when saving an edit
- ads: builds picture addresses
- ads: [UT-WEB-002] turns a server refusal into an ApiError with the detail
- messages and names: [UT-WEB-002] reads a plain message, a product-not-ready answer and a validation list
- messages and names: has a kind sentence for everything else
- messages and names: maps server statuses to the dashboard's names
- messages and names: uses port 8000 only when the page runs on the Vite dev port
- rewrite with AI: asks for one text and shows the server's reason when no AI is available
- navbar avatar: paints the saved photo and marks the button
- navbar avatar: keeps the letter when there is no photo
- verification, approval and download: runs the server's checks and returns its report
- verification, approval and download: asks the server to approve, and keeps its code and request id when it refuses
- verification, approval and download: downloads the approved picture from the gated address, and reports a refusal
- approvalState: allows Approve only for a current, verified report, and Download only after approval
- approvalState: blocks both while there is no ad, no report, a stale or failed report, or work in progress
- approvalState: says what to do next

</details>

#### `web/src/features/profile/avatarCrop.test.ts`

**What it checks:** Profile photo crop: zoom, dragging the focus, and the frame style.

**Tests:** 6. **Case IDs:** none yet (listed in `tests/traceability-baseline.txt`, task P1-25).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/profile/avatarCrop.test.ts
npx vitest run src/features/profile/avatarCrop.test.ts -t "shows the whole short side at zoom 1"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- cropSquare: shows the whole short side at zoom 1
- cropSquare: zooms in on a smaller square and follows the focus
- cropSquare: keeps odd values inside the photo
- dragFocus: dragging down moves the focus up, and stays inside 0..100
- dragFocus: does nothing along a side that has no spare room
- frameStyle: scales the photo so the chosen square fills the frame

</details>

#### `web/src/features/editor/cutout.test.ts`

**What it checks:** Remove background: applying the mask, scaling, and the VITE_FEATURE_CUTOUT flag that keeps it off by default, what goes into the model and comes out, when the graphics card is used, and what happens when something fails (proposed: UT-WEB-057..059).

**Tests:** 14. **Case IDs:** UT-WEB-043, UT-WEB-044.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/cutout.test.ts
npx vitest run src/features/editor/cutout.test.ts -t "writes the mask into the alpha channel a"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- applyMask: writes the mask into the alpha channel and leaves the colours alone
- applyMask: refuses a mask of the wrong size
- fitWithin: scales a big photo down and keeps its shape
- fitWithin: never scales a small photo up
- the VITE_FEATURE_CUTOUT flag: [UT-WEB-043] is off unless it is exactly "true"
- the VITE_FEATURE_CUTOUT flag: [UT-WEB-043] is off by default and on when the build sets it
- the VITE_FEATURE_CUTOUT flag: [UT-WEB-044] when off, removeBackground refuses before loading the library or the model
- what goes into the model and what comes out: gives the colours one after the other, around zero, and leaves out the alpha
- what goes into the model and what comes out: stretches the answer to a mask, and says so when no product was found
- the way the model is run: uses the graphics card only when there is a real one and enough memory
- the way the model is run: on a photo: gives a smaller picture with the mask as its clear parts and frees the memory
- the way the model is run: on a photo: goes on without the graphics card when that fails
- the way the model is run: on a photo: says why when nothing works, and never runs a broken download
- the way the model is run: is offered only where WebAssembly runs

</details>

#### `web/src/shared/lib/photoPrep.test.ts`

**What it checks:** Photos are shrunk before upload only when they are too big, keep their shape, and fall back to the original if unreadable.

**Tests:** 7. **Case IDs:** none yet (listed in `tests/traceability-baseline.txt`, task P1-25).

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/lib/photoPrep.test.ts
npx vitest run src/shared/lib/photoPrep.test.ts -t "sends a photo that already fits exactly "   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- prepareForUpload: sends a photo that already fits exactly as it is
- prepareForUpload: sends a mid-size photo with few pixels exactly as it is
- prepareForUpload: shrinks a photo with too many pixels even when its bytes fit
- prepareForUpload: shrinks a big photo to a JPEG copy with the same shape
- prepareForUpload: lowers the quality until it fits
- prepareForUpload: does not enlarge a small picture
- prepareForUpload: falls back to the original if the photo cannot be read

</details>

#### `web/src/features/ads/postText.test.ts`

**What it checks:** Social post text for Facebook, WhatsApp, Reels and Instagram, hashtags, and Bangla labels.

**Tests:** 9. **Case IDs:** none yet (listed in `tests/traceability-baseline.txt`, task P1-25).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/postText.test.ts
npx vitest run src/features/ads/postText.test.ts -t "joins words and drops symbols"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- hashtag: joins words and drops symbols
- buildPost: Facebook: the detailed caption with the user's details
- buildPost: leaves out the lines the user gave nothing for
- buildPost: Facebook: does not repeat the name when the headline is the same
- buildPost: WhatsApp: short and direct, no hashtags
- buildPost: Facebook Reels: two features and its own hashtags
- buildPost: Instagram Reels: three features, DM line and save line
- buildPost: uses what the user typed for delivery and ordering
- buildPost: writes the labels in Bangla

</details>

#### `web/src/features/ads/postLimits.test.ts`

**What it checks:** The post text of each platform: its own template, its length, its hashtags, and no promise the seller did not make.

**Tests:** 6. **Case IDs:** REG-044; the others none yet (proposed: UT-POST-001..005).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/postLimits.test.ts
npx vitest run src/features/ads/postLimits.test.ts -t "has its own words for Facebook"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the post text of each platform: has its own words for Facebook, Instagram, a WhatsApp status and both Reels
- the post text of each platform: fits the platform, and never cuts the name or the price
- the post text of each platform: shortens the description before what the seller says about ordering
- the post text of each platform: takes its hashtags from the product and the brand only
- the post text of each platform: keeps the vowel signs of Bangla words in a hashtag (REG-044)
- the post text of each platform: promises no delivery that the seller did not write

</details>

#### `web/src/shared/lib/money.test.ts`

**What it checks:** Prices in the web app are written as the server writes them on the ad.

**Tests:** 1. **Case IDs:** UT-FMT-004.

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/lib/money.test.ts
npx vitest run src/shared/lib/money.test.ts -t "is written as the server writes it"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- a price: is written as the server writes it on the ad (UT-FMT-004)

</details>

#### `web/src/features/editor/showPrice.test.ts`

**What it checks:** The price in the editor, from what was typed.

**Tests:** 2. **Case IDs:** UT-FMT-004.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/showPrice.test.ts
npx vitest run src/features/editor/showPrice.test.ts -t "is written as on the finished ad"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the price in the editor: is written as on the finished ad, however it was typed (UT-FMT-004)
- the price in the editor: stays as typed while it is not a price yet (UT-FMT-004)

</details>

#### `web/src/features/editor/components/PostCard.test.tsx`

**What it checks:** The box with the post text says how long the text is and stops at the limit.

**Tests:** 1. **Case IDs:** none yet (proposed: UT-POST-006).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/components/PostCard.test.tsx
npx vitest run src/features/editor/components/PostCard.test.tsx -t "says how long the text is"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the box with the post text: says how long the text is, and stops at what the platform takes

</details>

#### `web/src/shared/api/csrf.test.ts`

**What it checks:** The web side of CSRF: reading the token cookie and adding the header only to changes sent to our own API.

**Tests:** 9. **Case IDs:** SEC-CSRF-001.

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/api/csrf.test.ts
npx vitest run src/shared/api/csrf.test.ts -t "finds the token among other cookies"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- readCsrfToken: [SEC-CSRF-001] finds the token among other cookies
- readCsrfToken: [SEC-CSRF-001] returns null when there is no token
- withCsrf: [SEC-CSRF-001] adds the header to a POST to the API
- withCsrf: [SEC-CSRF-001] adds the header to a …
- withCsrf: [SEC-CSRF-001] keeps the headers the caller set
- withCsrf: [SEC-CSRF-001] leaves a GET alone
- withCsrf: [SEC-CSRF-001] never sends the token to another site
- withCsrf: [SEC-CSRF-001] sends nothing extra when the cookie is not there yet
- installCsrf: [SEC-CSRF-001] wraps window.fetch only once

</details>

#### `web/src/shared/lib/nav.test.ts`

**What it checks:** In-app navigation without page reloads, while new-tab, download and outside links are left to the browser.

**Tests:** 3. **Case IDs:** UT-WEB-004, UT-WEB-005, UT-WEB-006.

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/lib/nav.test.ts
npx vitest run src/shared/lib/nav.test.ts -t "takes a link to another page of the app"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- appLinkTarget: [UT-WEB-004] takes a link to another page of the app
- appLinkTarget: [UT-WEB-005] leaves new-tab, download, outside and modified clicks to the browser
- appLinkTarget: [UT-WEB-006] does not reload the page that is already open

</details>

#### `web/src/shared/lib/utils.test.ts`

**What it checks:** The cn() class-name helper.

**Tests:** 2. **Case IDs:** UT-WEB-042.

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/lib/utils.test.ts
npx vitest run src/shared/lib/utils.test.ts -t "joins class names and drops falsy ones"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- cn: [UT-WEB-042] joins class names and drops falsy ones
- cn: [UT-WEB-042] lets a later Tailwind class win over an earlier one

</details>

#### `web/src/shared/i18n/locales/locales.test.ts`

**What it checks:** English and Bangla have the same keys, no empty text, and Bangla text really is Bangla.

**Tests:** 3. **Case IDs:** UT-WEB-003, UT-WEB-041.

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/i18n/locales/locales.test.ts
npx vitest run src/shared/i18n/locales/locales.test.ts -t "English and Bangla have the same keys"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- locales: [UT-WEB-003] English and Bangla have the same keys
- locales: [UT-WEB-041] no text is empty
- locales: [UT-WEB-041] Bangla text is really Bangla, apart from names and symbols

</details>

#### `web/src/features/editor/routes/Create.test.tsx`

**What it checks:** The React Create page keeps every data-testid of the old page and starts at step 1 with Approve and Download off.

**Tests:** 2. **Case IDs:** none yet (listed in `tests/traceability-baseline.txt`, task P1-25).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/routes/Create.test.tsx
npx vitest run src/features/editor/routes/Create.test.tsx -t "keeps every data-testid of the old page,"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- Create page in React: keeps every data-testid of the old page, so the browser tests still find each part
- Create page in React: starts at step 1 with Approve and Download off

</details>

#### `web/src/features/home/routes/Legal.test.tsx`

**What it checks:** The Terms and Privacy pages can be read in Bangla and switched back to English.

**Tests:** 1. **Case IDs:** UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/home/routes/Legal.test.tsx
npx vitest run src/features/home/routes/Legal.test.tsx -t "… can be read in Bangla and switched bac"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the notices in Bangla: [UT-WEB-003] … can be read in Bangla and switched back

</details>

#### `web/src/features/home/routes/Privacy.test.tsx`

**What it checks:** The privacy notice says what is kept, which AI and email services are used, and that photos are not sent to an AI.

**Tests:** 1. **Case IDs:** UT-WEB-007.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/home/routes/Privacy.test.tsx
npx vitest run src/features/home/routes/Privacy.test.tsx -t "says what is kept, the AI and email serv"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- Privacy notice: says what is kept, the AI and email services, and that photos are not sent to an AI

</details>

#### `web/src/features/home/routes/Terms.test.tsx`

**What it checks:** The terms say what the site is, who is responsible for ads, and link to the privacy notice.

**Tests:** 1. **Case IDs:** none yet (listed in `tests/traceability-baseline.txt`, task P1-25).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/home/routes/Terms.test.tsx
npx vitest run src/features/home/routes/Terms.test.tsx -t "says what the site is, who is responsibl"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- Terms of use: says what the site is, who is responsible for ads, and links to the privacy notice

</details>

#### `web/src/features/editor/routes/picture.test.tsx`

**What it checks:** The picture on the create page: saved first, preview after a change, saved again when a preview is refused.

**Tests:** 5. **Case IDs:** UT-WEB-021.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/routes/picture.test.tsx
```

<details><summary>Every test in this file</summary>

- the picture on the create page: [UT-WEB-021] shows the saved picture first, and the server's preview after a change
- the picture on the create page: [UT-WEB-021] puts a handle over each piece where the spec says
- the picture on the create page: [UT-WEB-021] warns about Bangla letters on the ad, not about those in the description, which is no part of it
- the picture on the create page: [UT-WEB-021] never stretches a picture of another size
- the picture on the create page: [UT-WEB-021] goes back to the saved picture when a preview is refused

</details>

#### `web/src/features/editor/model.test.ts`

**What it checks:** The ad editor model: saved layouts round-trip, hidden extra texts are not saved, risky claims found and fixed, Bangla digits.

**Tests:** 5. **Case IDs:** none yet (listed in `tests/traceability-baseline.txt`, task P1-25); REG-045.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/model.test.ts
npx vitest run src/features/editor/model.test.ts -t "a saved layout comes back as the same pi"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the ad editor's model: a saved layout comes back as the same pieces
- the ad editor's model: empty extra texts are not saved, shown or hidden
- the ad editor's model: risky claims are found unless allowed, and Fix it takes them out
- the ad editor's model: Bangla ads show Bangla digits
- the ad editor's model: [REG-045] a hidden added text is saved with its place and words, and comes back hidden

</details>

#### `web/src/features/editor/reducer.test.ts`

**What it checks:** Every change that can be made to an ad, and the 50 undo steps.

**Tests:** 19. **Case IDs:** UT-WEB-001 (others proposed as UT-WEB-024).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/reducer.test.ts
```

<details><summary>Every test in this file</summary>

- the editor's reducer: [UT-WEB-001] moves, resizes, goes back twice and forward once
- the editor's reducer: [UT-WEB-024] keeps the last 50 steps
- the editor's reducer: [UT-WEB-024] makes one step of a change made in many small parts
- the editor's reducer: [UT-WEB-024] knows whether there is a way back or forward
- the editor's reducer: [UT-WEB-024] cannot resize words whose size on the screen is not known
- the editor's reducer: [UT-WEB-024] does not make a step when nothing changed
- the editor's reducer: [UT-WEB-024] keeps a moved piece on the ad
- the editor's reducer: [UT-WEB-024] keeps the whole photo on the ad when it is moved
- the editor's reducer: [UT-WEB-024] takes a photo without a size for one that fills the ad
- the editor's reducer: [UT-WEB-024] resizes from each corner, and keeps the opposite one in its place
- the editor's reducer: [UT-WEB-024] keeps the letters inside the sizes the server draws
- the editor's reducer: [UT-WEB-024] changes words and colours, and goes back to the standard colours
- the editor's reducer: [UT-WEB-024] hides a piece, forgets that it was picked, and shows it again
- the editor's reducer: [UT-WEB-024] adds a text, hides it or removes it, and gives it back
- the editor's reducer: [UT-WEB-024] adds no more texts than the server draws
- the editor's reducer: [UT-WEB-024] points and zooms the photo, and puts it back
- the editor's reducer: [UT-WEB-024] changes the look of the whole ad
- the editor's reducer: [UT-WEB-024] forgets a picked piece that is no longer there after going back
- the editor's reducer: [UT-WEB-024] opens another ad with a history of its own

</details>

#### `web/src/features/editor/routes/adFlow.test.tsx`

**What it checks:** The create page from an empty form to the download, a saved ad, help from the AI, and what the page says when the server refuses.

**Tests:** 25. **Case IDs:** UT-WEB-025, REG-045, REG-047.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/routes/adFlow.test.tsx
```

<details><summary>Every test in this file</summary>

- making an ad: [UT-WEB-025] asks for the photo, the name and the price, one at a time
- making an ad: [UT-WEB-025] makes the ad from what was typed, then checks, approves and downloads it
- making an ad: [UT-WEB-025] says why an ad could not be made, and keeps what was typed
- a saved ad: [UT-WEB-025] opens as it was left: places, colours, added texts, background and post
- a saved ad: [UT-WEB-025] says when it cannot be opened
- a saved ad: [UT-WEB-025] shows what is wrong and cannot be approved
- a saved ad: [UT-WEB-025] shows every readability result, in Bangla when it passed
- a saved ad: [UT-WEB-025] marks what stops the ad apart from advice, and leads to where it can be repaired
- a saved ad: [UT-WEB-025] finds a risky claim at once and takes it out when asked
- a saved ad: [UT-WEB-025] says when a change is not saved, and when a check, approval or download is refused
- a saved ad: [UT-WEB-025] refuses a download the server no longer allows
- help from the AI: [UT-WEB-025] writes one text again, and says when it cannot
- help from the AI: [UT-WEB-025] paints a background in the chosen mood, which can be taken back
- the photo, the logo and the post: [UT-WEB-025] shows the photo without its background only when the person keeps it
- the photo, the logo and the post: [REG-047] says what to do about a photo that is too small, and keeps the form
- the photo, the logo and the post: [REG-047] makes the ad with a small photo and says that it may look blurry
- the photo, the logo and the post: [REG-047] does not blame the photo for a refused logo, or a small photo for a later failure
- the photo, the logo and the post: [UT-WEB-025] makes the ad with the photo that was kept without its background
- the photo, the logo and the post: [UT-WEB-025] makes the ad with the original photo when the server refuses the cutout, and says so
- the photo, the logo and the post: [UT-WEB-025] takes the background out of a saved ad's photo, puts it back, and works it out only once
- the photo, the logo and the post: [UT-WEB-025] keeps the photo of a saved ad when the cutout is refused
- the photo, the logo and the post: [UT-WEB-025] saves a logo for the brand, or says why not
- the photo, the logo and the post: [UT-WEB-025] copies the text for the chosen platform
- the photo, the logo and the post: [UT-WEB-025] keeps the language of an ad that is written, and says how to change it
- a saved ad: [REG-045] keeps a hidden added text: saved, gone from the ad, and shown again after a reload

</details>

#### `web/src/features/editor/routes/editing.test.tsx`

**What it checks:** Keys, dragging, typing on the ad, the cards beside it, the first-visit guide and saving on the create page.

**Tests:** 16. **Case IDs:** UT-WEB-023.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/routes/editing.test.tsx
```

<details><summary>Every test in this file</summary>

- editing on the ad: [UT-WEB-023] moves a piece with the arrow keys, by 1 or with Shift by 10 percent
- editing on the ad: [UT-WEB-023] goes back and forward with the keyboard; a held arrow key is one step
- editing on the ad: [UT-WEB-023] leaves Ctrl+Z in a text box to the box
- editing on the ad: [UT-WEB-023] hides a piece with Delete and leaves the keyboard on its Show button
- editing on the ad: [UT-WEB-023] drags a piece as one step, cancels the approval and saves once after the pause
- editing on the ad: [UT-WEB-023] resizes with a corner
- editing on the ad: [UT-WEB-023] does not take a trembling finger for a drag, and puts a piece back when the touch is taken away
- editing on the ad: [UT-WEB-023] keeps what was typed just before a drag that is interrupted
- editing on the ad: [UT-WEB-023] gives the old words back on Escape, also to the server
- editing on the ad: [UT-WEB-023] saves the last change when the page is left before the pause is over
- the guide on a first visit: [UT-WEB-023] opens with the keyboard on Start, keeps Tab inside and closes with Escape
- the guide on a first visit: [UT-WEB-023] closes with a click outside, and stays away when the person asked for it
- the cards beside the ad: [UT-WEB-023] takes a photo that is dropped on the form
- the cards beside the ad: [UT-WEB-023] changes colours, sizes, the photo and the background, each as one step
- the cards beside the ad: [UT-WEB-023] adds a text, ready to be typed over, and removes it again
- the cards beside the ad: [UT-WEB-023] writes the post again from the details

</details>

#### `web/src/app/router.test.ts`

**What it checks:** Which way the page slides on a page change: forward when going deeper, back when going up, a gentle rise between pages of the same level.

**Tests:** 3. **Case IDs:** UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/app/router.test.ts
npx vitest run src/app/router.test.ts -t "goes forward when the next page is deepe"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the direction of a page change: [UT-WEB-003] goes forward when the next page is deeper in the app
- the direction of a page change: [UT-WEB-003] goes back when the next page is higher up
- the direction of a page change: [UT-WEB-003] rises gently between pages of the same level and does nothing on the same page

</details>

#### `web/src/shared/i18n/serverWords.test.ts`

**What it checks:** Every sentence and finding has a text in English and Bangla, and is said in the page's language.

**Tests:** 8 test functions. **Case IDs:** none yet (proposed: UT-WEB-068).

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/i18n/serverWords.test.ts
```

<details><summary>Every test in this file</summary>

- have a text in both languages, with the same values
- are not English in the Bangla list
- are said in the page's language
- stay as the server wrote them when the code is unknown or missing
- can hold another sentence and the name of a part
- name the pieces of the ad
- say what differs from the product
- stay English for a check from an older version

</details>

#### `web/src/shared/api/serverWords.test.ts`

**What it checks:** A refusal and the problems of a form in Bangla.

**Tests:** 1 test function. **Case IDs:** none yet (proposed: UT-WEB-069).

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/api/serverWords.test.ts
```

<details><summary>Every test in this file</summary>

- says a refusal and the problems of a form in Bangla

</details>

#### `web/src/features/editor/serverWords.test.ts`

**What it checks:** What a product still needs, said by the editor in Bangla.

**Tests:** 1 test function. **Case IDs:** none yet (proposed: UT-WEB-069).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/serverWords.test.ts
```

<details><summary>Every test in this file</summary>

- says in the editor what a product still needs in Bangla

</details>

#### `web/src/features/ads/components/CheckRow.test.tsx`

**What it checks:** What a check found in Bangla, and English for an unknown code.

**Tests:** 1 test function. **Case IDs:** none yet (proposed: UT-WEB-069).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/components/CheckRow.test.tsx
```

<details><summary>Every test in this file</summary>

- shows what a check found in Bangla, and English only when the server is newer than the page

</details>

#### `web/src/features/profile/components/bellWords.test.tsx`

**What it checks:** The site's own notifications in Bangla.

**Tests:** 1 test function. **Case IDs:** none yet (proposed: UT-WEB-069).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/profile/components/bellWords.test.tsx
```

<details><summary>Every test in this file</summary>

- says the site's own messages in Bangla and leaves an admin's as written

</details>

#### `web/src/app/taps.test.ts`

**What it checks:** A tap while a page change is animated reaches the page.

**Tests:** 3 test functions. **Case IDs:** none yet (proposed: UT-WEB-067).

**Run it by hand:**

```bash
cd web
npx vitest run src/app/taps.test.ts
```

<details><summary>Every test in this file</summary>

- ends the animation and reaches what lies under it, once
- leaves every other tap alone
- does nothing where there is nothing to press

</details>

#### `web/src/app/guards.test.tsx`

**What it checks:** Which page opens for a visitor, an unconfirmed and a confirmed person, the older links to sign-in, and the email-confirmed message.

**Case IDs:** UT-WEB-016, UT-WEB-036.

**Run it by hand:**

```bash
cd web
npx vitest run src/app/guards.test.tsx
```

#### `web/src/features/editor/preview.test.ts`

**What it checks:** When the editor asks for a new picture: after 300 ms, one at a time, newest state only, and what happens on failure.

**Tests:** 5. **Case IDs:** UT-WEB-021.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/preview.test.ts
```

<details><summary>Every test in this file</summary>

- the preview of the ad: [UT-WEB-021] asks 300 ms after the last change, once, with the newest state
- the preview of the ad: [UT-WEB-021] draws one picture at a time, and then only the newest state
- the preview of the ad: [UT-WEB-021] does not ask again for a state that is already in the picture, or when there is no ad
- the preview of the ad: [UT-WEB-021] tells the editor about a failure and tries again with the next change
- the preview of the ad: [UT-WEB-021] forgets answers and changes from before it was dropped

</details>

#### `web/src/features/editor/renderSpec.test.tsx`

**What it checks:** Loading the render spec, the preview request, and the notice about Bangla letters.

**Tests:** 7. **Case IDs:** UT-WEB-022.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/renderSpec.test.tsx
```

<details><summary>Every test in this file</summary>

- the render spec: [UT-WEB-022] opens the editor when it has arrived
- the render spec: [UT-WEB-022] says when it could not be loaded, and tries again on request
- drawPreview: [UT-WEB-022] sends the ad with its changes and gives back the picture
- the notice about missing letters: a Bangla ad
- the notice about missing letters: Bangla words on an English ad
- the notice about missing letters: an English ad with the taka sign
- the notice about missing letters: a renderer that has the letters

</details>

#### `web/src/features/home/adDemo.test.ts`

**What it checks:** The sample ad: prices in both kinds of digits, box and slider together, and what counts as a problem.

**Tests:** 5. **Case IDs:** UT-WEB-019.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/home/adDemo.test.ts
npx vitest run src/features/home/adDemo.test.ts -t "reads a price as people type it, in both kinds of digits"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the sample ad: [UT-WEB-019] reads a price as people type it, in both kinds of digits
- the sample ad: [UT-WEB-019] keeps the price box, the slider and the price tag together
- the sample ad: [UT-WEB-019] does not guess a price it cannot read
- the sample ad: [UT-WEB-019] finds a wrong price, a risky claim and a common typo
- the sample ad: [UT-WEB-019] follows the steps of the workflow, and every change asks for a new check

</details>

#### `web/src/features/home/home.test.tsx`

**What it checks:** The home page: words, links, account menu, sample ad, feature cards, examples and motion.

**Tests:** 20. **Case IDs:** UT-WEB-020, UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/home/home.test.tsx
npx vitest run src/features/home/home.test.tsx -t "has its words in both languages, with the emphasised words of the headline marked"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the home page: [UT-WEB-020] has its words in both languages, with the emphasised words of the headline marked
- the home page: [UT-WEB-020] has no accessibility problems, for a visitor and for a signed-in person
- the home page: [UT-WEB-020] leads visitors to sign-in, sign-up, the notices and every section
- the top bar: [UT-WEB-003] shows the notification bell in the top bar only when signed in
- the top bar: [UT-WEB-020] shows the account, and the visitor's links again after signing out
- the top bar: [UT-WEB-020] shows the photo and the admin link to those who have them
- the top bar: [UT-WEB-020] closes the small-screen menu after a choice, a click beside it and Escape
- the sample ad on the page: [UT-WEB-020] shows what is typed in the form on the ad, and what is typed on the ad in the form
- the sample ad on the page: [UT-WEB-020] generates only with complete details, and moves the workflow on
- the sample ad on the page: [UT-WEB-020] leads from a workflow step to its place in the sample, and plays the tour once
- the feature cards: [UT-WEB-020] types the new price over the end of the old one
- the feature cards: [UT-WEB-020] plays a card while it holds the focus, and stops when a finger touches something else
- the feature cards: [UT-WEB-020] shows the result at once to people who asked for less motion
- the feature cards: [UT-WEB-020] lets the visitor pick a file format and a language
- the examples: [UT-WEB-020] changes with a click and the arrow keys, and goes round at the end
- the examples: [UT-WEB-020] puts the example on the sample ad
- the examples: [UT-WEB-020] writes the numbers in Bangla digits on the Bangla page
- the motion of the page: [UT-WEB-020] lets each part rise in once, when it comes into view, and turns the card
- the motion of the page: [UT-WEB-020] holds still for people who asked for less motion
- the motion of the page: [UT-WEB-020] moves the shield with the mouse only

</details>

#### `web/src/features/brands/brands.test.tsx`

**What it checks:** The brands page: list, add, change, archive and restore, and what happens when the server refuses.

**Tests:** 9 test functions. **Case IDs:** UT-WEB-026.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/brands/brands.test.tsx
```

<details><summary>Every test in this file</summary>

- lists the brands, and archived ones only when asked
- says what to do first, and offers a new try when the list does not load
- makes a brand with colours and a logo
- asks for a name before anything is sent
- changes a brand without touching its fonts, which the form does not show
- does not make the brand twice when only its logo was refused
- hides an archived brand at once, and brings it back when the server refuses
- restores a brand, unless another one took its name
- %s is as long as the API allows

</details>

#### `web/src/features/brands/profile.test.tsx`

**What it checks:** The brand profile in the form: what is sent, what is refused, and the colours taken from the logo.

**Tests:** 8 test functions. **Case IDs:** none yet (proposed: UT-WEB-047, UT-WEB-048).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/brands/profile.test.tsx
```

<details><summary>Every test in this file</summary>

- saves everything that was filled in
- shows what is saved, and sends only the parts of the profile that changed
- clears a box that was saved while the logo was refused
- lets a person choose three traits and no more
- marks the number the server refused, and a word that is in both lists
- come from the saved logo, or from the one just chosen
- are five in all, and a brand without a logo has nothing to take them from
- %s is as long as the API allows (5 cases)

</details>

#### `web/src/features/briefs/briefs.test.tsx`

**What it checks:** The briefs page: both tabs, the form, and the chips and questions from free words.

**Tests:** 13 test functions. **Case IDs:** none yet (proposed: UT-WEB-051..053).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/briefs/briefs.test.tsx
```

<details><summary>Every test in this file</summary>

- shows what each brief is for
- sends a person without a product to the products page first
- makes a brief from three answers and leaves the price alone when it did not change
- saves a changed price in the product before the brief
- says that a product without a photo cannot have a brief yet
- opens a saved brief; its product stays
- says that the product has to come back before its brief can
- fills in the form and shows each value it understood as a chip that leads to its box
- asks at most two things, and takes a question back once it is answered
- sends the product that is already chosen, and keeps what the words did not say
- says so when nothing was understood, or when the words were refused
- shows and makes own audiences
- works on the Bangla page

</details>

#### `web/src/features/briefs/variants.test.tsx`

**What it checks:** The page with the three suggested ads of a brief.

**Tests:** 6 test functions. **Case IDs:** none yet (proposed: UT-WEB-054).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/briefs/variants.test.tsx
```

<details><summary>Every test in this file</summary>

- makes three in one job and shows each with its reasons
- says that it is working, and why a job failed
- opens the ad that a pick made, and leads back to one that was picked before
- says why a pick was refused and asks which suggestions are left
- names the real background when the plan had hoped for another, and says who planned
- has a page for a brief that is not there, and works in Bangla

</details>

#### `web/src/features/editor/designedAd.test.ts`

**What it checks:** A suggested ad in the editor: its own places and colours, its badge and its contact.

**Tests:** 5 test functions. **Case IDs:** none yet (proposed: UT-WEB-055).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/editor/designedAd.test.ts
```

<details><summary>Every test in this file</summary>

- starts with the pieces its design shows, in the places of its arrangement
- takes its colours from the design, not from a colour set
- saves and loads the badge and the contact like the other pieces
- keeps its arrangement in another size
- falls back to the usual places when the server no longer knows the arrangement

</details>

#### `web/src/shared/api/jobs.test.ts`

**What it checks:** Waiting for work the server does outside the request.

**Tests:** 3 test functions. **Case IDs:** none yet (proposed: UT-WEB-056).

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/api/jobs.test.ts
```

<details><summary>Every test in this file</summary>

- asks until it is finished, also over a short failure of the server
- throws at once what the job failed with, also when that is a server error
- gives up when the job is not there, the server stays away or it takes too long

</details>

#### `web/src/features/briefs/schemas.test.ts`

**What it checks:** What the brief and audience forms accept and send.

**Tests:** 10 test functions. **Case IDs:** none yet (proposed: UT-WEB-049, UT-WEB-050).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/briefs/schemas.test.ts
```

<details><summary>Every test in this file</summary>

- needs a product, a price and a goal, and nothing else
- sends only what was chosen, so the server picks the rest
- sends the buyers as a group of the playbook or as an own audience
- asks for the offer and for the festival when the choices need them
- refuses a last day that is over, unless it was saved so before
- does not send a last day that did not change
- %s is as long as the API allows
- needs only a name; any place and any spending are sent as null
- refuses ages that cannot be right and too many interests
- a name is as long as the API allows

</details>

#### `web/src/features/products/products.test.tsx`

**What it checks:** The products page, its form and photo, in both languages.

**Tests:** 8 test functions, 10 runs with parameters. **Case IDs:** UT-WEB-027, REG-047.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/products/products.test.tsx
```

<details><summary>Every test in this file</summary>

- shows each product with its photo, brand, price and unit
- writes the price in Bangla digits on the Bangla page
- sends a person without a brand to the brands page first
- makes a product under an active brand, with its photo
- opens a product as it was saved, and names the box the server refused
- [REG-047] says that a photo is too small, and keeps what was typed (English and Bangla)
- [REG-047] saves a small photo and says what would be better (English and Bangla)
- says that the brand has to come back before its product can

</details>

#### `web/src/features/products/schemas.test.ts`

**What it checks:** The rules of the product form, and that its limits are the API's.

**Tests:** 7 test functions. **Case IDs:** UT-WEB-028.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/products/schemas.test.ts
```

<details><summary>Every test in this file</summary>

- reads %s
- does not guess what %j means
- sends the price as it was typed, one entry per line, and null for what is empty
- needs a brand and a name; the price can wait
- refuses prices that cannot be right
- refuses lists that are too long
- %s.%s is as long as the API allows

</details>

#### `web/src/app/AppFrame.test.tsx`

**What it checks:** The top bar of the signed-in pages: links, language, sign out.

**Tests:** 1 test functions. **Case IDs:** UT-WEB-029.

**Run it by hand:**

```bash
cd web
npx vitest run src/app/AppFrame.test.tsx
```

<details><summary>Every test in this file</summary>

- links the pages, follows the language and signs out to the home page

</details>

#### `web/src/features/ads/gallery.test.tsx`

**What it checks:** The dashboard: ads with their status, filters, pages.

**Tests:** 8 test functions. **Case IDs:** UT-WEB-030.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/gallery.test.tsx
```

<details><summary>Every test in this file</summary>

- shows each ad with its picture and its status in words
- speaks Bangla, dates included
- asks the server for the status and the product in the address
- leaves out a filter that makes no sense
- loads the next page when asked, and only while there is one
- says how to start when there is no ad, and how to go on when none matches
- keeps the filters while none matches
- offers another try when the list cannot be loaded

</details>

#### `web/src/features/ads/adPage.test.tsx`

**What it checks:** The page of one ad: checks, approve, download, share, history.

**Tests:** 23 test functions. **Case IDs:** UT-WEB-031.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/adPage.test.tsx
```

<details><summary>Every test in this file</summary>

- checks the ad when it opens and shows each result
- says in Bangla what each readability rule found in order, and shows advice beside it
- allows approving only after the checks passed, and leaving the app only after approving
- explains a problem and does not offer to approve
- does not call an empty run or an unknown result passed
- takes the approval back when the check finds a new problem
- says so when the check fails, and tries again
- checks again when the server does not accept the approval
- saves the picture under the product's name
- asks for the ad again when the server refuses the download
- shares the file with the text of the chosen platform
- asks for one more click when the browser wants a fresh one, without loading the picture twice
- saves the picture and copies the text when the browser keeps refusing
- says nothing when the person closes the share window
- saves the picture and copies the text where nothing can be shared
- copies the text alone, or selects it when that is not allowed
- shares the picture alone when the product's facts cannot be loaded
- shows the versions with their pictures, older ones when asked
- goes back to an earlier version, which is checked again
- says why going back was refused
- speaks Bangla, but keeps the language of the ad in its post text
- says that %s is not here
- offers another try when the ad cannot be loaded

</details>

#### `web/src/features/ads/readPicture.test.ts`

**What it checks:** The picture is prepared and read piece by piece with files of this site.

**Tests:** 11 test functions. **Case IDs:** none yet (proposed: UT-WEB-063).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/readPicture.test.ts
```

<details><summary>Every test in this file</summary>

- makes the words black on white with a white edge around them
- turns light words on a dark ground around
- leaves words blank that are almost as light as their ground: a person cannot read them either
- leaves a part without words empty
- reads each piece where the server says its words are, one language after the other
- takes every file from this site
- does not load the reader for an ad without words
- gives the memory back when reading fails
- says so when the reader does not start
- gives up on a reader that never answers
- is offered only where it can run

</details>

#### `web/src/features/ads/readBack.test.tsx`

**What it checks:** The button that reads the words back, and its result.

**Tests:** 6 test functions. **Case IDs:** none yet (proposed: UT-WEB-064).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/readBack.test.tsx
```

<details><summary>Every test in this file</summary>

- says what it costs, and sends only what was read
- shows the advice and still lets the seller approve
- says so when the reader fails, and can try again
- gives the server's reason when it refuses the reading
- is not offered by a browser that cannot do it
- names the check in Bangla

</details>

#### `web/src/features/ads/opinion.test.tsx`

**What it checks:** The button that asks an AI for its opinion, and the advice.

**Tests:** 4 test functions. **Case IDs:** none yet (proposed: UT-WEB-070).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/opinion.test.tsx
```

<details><summary>Every test in this file</summary>

- says that the picture is sent, asks only after the press, and shows the advice
- is not offered when no AI can be asked
- says so when the free limit is used up, and can be tried again
- is in Bangla on the Bangla page, with the Bangla note

</details>

#### `web/src/features/ads/scorecard.test.tsx`

**What it checks:** The results by category and colour, and the Fix buttons.

**Tests:** 13 test functions. **Case IDs:** none yet (proposed: UT-WEB-065, UT-WEB-066).

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/scorecard.test.tsx
```

<details><summary>Every test in this file</summary>

- groups the results, with what stops the ad first and what passed last
- does not call a result it does not know passed
- keeps Approve closed while something red is left, and open for advice
- says that only advice is left instead of that all passed
- is offered only where the server can repair the problem
- repairs one problem, shows the new version and its check, and lets the person approve
- repairs everything at once
- says when the problem could not be repaired
- says when only a part was repaired
- gives the server's reason when it refuses, and checks the ad again
- warns that an approved ad needs a new approval afterwards
- locks the buttons while it works, so that nobody approves the old version
- speaks Bangla

</details>

#### `web/src/features/ads/post.test.ts`

**What it checks:** Which text goes with a shared ad.

**Tests:** 3 test functions. **Case IDs:** UT-WEB-032.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/ads/post.test.ts
```

<details><summary>Every test in this file</summary>

- is the person's own text for the platform they wrote it for, and ours for the others
- uses the ad's description only when it says more than the facts
- follows the language of the ad

</details>

#### `web/src/shared/lib/saveFile.test.ts`

**What it checks:** The file name of a saved picture.

**Tests:** 1 test functions. **Case IDs:** UT-WEB-032.

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/lib/saveFile.test.ts
```

<details><summary>Every test in this file</summary>

- names a saved picture after the product, with nothing a file name cannot hold

</details>

#### `web/src/features/admin/address.test.ts`

**What it checks:** Filters in the address of the admin pages, how long ago something was, and hours in the admin's time zone.

**Tests:** 7. **Case IDs:** UT-WEB-033, UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/admin/address.test.ts
npx vitest run src/features/admin/address.test.ts -t "come back as they were written"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the filters in an address: [UT-WEB-033] come back as they were written
- the filters in an address: [UT-WEB-033] are left out when they change nothing
- the filters in an address: [UT-WEB-033] are ignored when they make no sense
- the filters in an address: [UT-WEB-033] take a first and a last day at most 366 days apart
- numbers and times: [UT-WEB-003] moves UTC hours into the admin's time zone
- numbers and times: [UT-WEB-033] says how long ago something was, and after a week when
- numbers and times: [UT-WEB-033] ends the scale of a chart at a round number

</details>

#### `web/src/features/admin/numbers.test.tsx`

**What it checks:** The overview and the analytics: the numbers they are given, periods, charts and their tables, Bangla digits, empty and failed loads, accessibility.

**Tests:** 9. **Case IDs:** UT-WEB-033, UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/admin/numbers.test.tsx
npx vitest run src/features/admin/numbers.test.tsx -t "shows each number with its change, the s"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the overview: [UT-WEB-033] shows each number with its change, the suspended accounts and the top users
- the overview: [UT-WEB-033] draws the counts per day, and lists them in a table when asked
- the overview: [UT-WEB-033] asks for the period in the address and offers the others
- the overview: [UT-WEB-033] takes a first and a last day, and says what is wrong with them
- the overview: [UT-WEB-033] speaks Bangla, numbers and days included
- the overview: [UT-WEB-033] offers another try when the numbers cannot be loaded
- the analytics: [UT-WEB-033] names the hours in Bangla digits on the Bangla page
- the analytics: [UT-WEB-003] shows the database numbers it is given
- the analytics: [UT-WEB-003] says so when no ads were made and nobody was active

</details>

#### `web/src/features/admin/users.test.tsx`

**What it checks:** The user list and the page of one user: search, filters, order, pages, CSV, suspend, reactivate, roles, signing out, what the user made, accessibility.

**Tests:** 14. **Case IDs:** UT-WEB-034, UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/admin/users.test.tsx
npx vitest run src/features/admin/users.test.tsx -t "shows each user and leads to their page,"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the user list: [UT-WEB-034] shows each user and leads to their page, which can come back to the same list
- the user list: [UT-WEB-034] searches while the person types, and filters and sorts on the server
- the user list: [UT-WEB-034] empties the search box when the address loses the search
- the user list: [UT-WEB-034] downloads the users that match, and says why when it cannot
- the page of one user: [UT-WEB-034] shows who they are and how they use the app
- the page of one user: [UT-WEB-003] lists ads, products and brands, links the ad picture and says when more exist
- the page of one user: [UT-WEB-003] says so when what they made cannot be loaded
- the page of one user: [UT-WEB-034] suspends after asking, with the reason, and shows it
- the page of one user: [UT-WEB-034] does nothing when the admin changes their mind
- the page of one user: [UT-WEB-034] gives and takes admin access, reactivates and signs out everywhere
- the page of one user: [UT-WEB-034] tells the server's reason in the dialog when it refuses
- the page of one user: [UT-WEB-034] does not let admins suspend or demote themselves
- the page of one user: [UT-WEB-034] says when nobody has this number
- the page of one user: [UT-WEB-034] does not ask the server about an address without a number

</details>

#### `web/src/features/admin/log.test.tsx`

**What it checks:** The activity log, messages to one person or everyone, and problem reports, with their empty states, refusals and accessibility.

**Tests:** 12. **Case IDs:** UT-WEB-035, UT-WEB-003.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/admin/log.test.tsx
npx vitest run src/features/admin/log.test.tsx -t "says who did what, and which admin did i"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- the activity log: [UT-WEB-035] says who did what, and which admin did it to them
- the activity log: [UT-WEB-035] filters by period, kind and person, and downloads the same lines
- the activity log: [UT-WEB-035] says so when nothing matches
- messages to users: [UT-WEB-003] sends to everyone, clears the form and lists the message
- messages to users: [UT-WEB-003] finds one person by email and says so when nobody has it
- messages to users: [UT-WEB-003] asks for a title before sending
- messages to users: [UT-WEB-035] keeps the message when the server refuses it
- messages to users: [UT-WEB-035] has the limits of the API
- problem reports: [UT-WEB-003] lists the reports as text and closes one with an answer
- problem reports: [UT-WEB-035] shows the answered ones when asked, also of a deleted account
- problem reports: [UT-WEB-003] says so when there is nothing to show
- problem reports: [UT-WEB-035] keeps the answer when the server refuses it

</details>

#### `web/src/features/auth/signIn.test.tsx`

**What it checks:** Sign-in and admin sign-in: missing input, one answer for a wrong password, why the page opened, Bangla, the theme, and the page opened afterwards.

**Case IDs:** UT-WEB-015.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/auth/signIn.test.tsx
```

#### `web/src/features/auth/signUp.test.tsx`

**What it checks:** Sign-up: the emailed code (digits only, wrong, resend, too old), refused addresses, the domain suggestion, the terms.

**Case IDs:** UT-WEB-015.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/auth/signUp.test.tsx
```

#### `web/src/features/auth/passwordAndEmail.test.tsx`

**What it checks:** Forgot and reset password, and confirming an email address: input checks, the server's reasons, resend, sign out.

**Case IDs:** UT-WEB-003, UT-WEB-015.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/auth/passwordAndEmail.test.tsx
```

#### `web/src/features/auth/returnPath.test.ts`

**What it checks:** The page to open after signing in is always inside the app, never another site.

**Case IDs:** UT-WEB-017.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/auth/returnPath.test.ts
```

#### `web/src/features/auth/watchSession.test.ts`

**What it checks:** A 401 or a suspended account ends the session once and empties the cache; a wrong password does not.

**Case IDs:** UT-WEB-016.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/auth/watchSession.test.ts
```

#### `web/src/features/profile/routes/profile.test.tsx`

**What it checks:** The profile page: details, password and photo are checked, saved, and a refusal is told.

**Tests:** 6. **Case IDs:** UT-WEB-039.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/profile/routes/profile.test.tsx
```

<details><summary>Every test in this file</summary>

- shows who is signed in, and saves the details with an emptied field as nothing
- asks for a name before it sends anything, and shows why the server refused
- changes the password and empties the boxes, but keeps them after a refusal
- cuts the photo as it was dragged and zoomed, saves it and can remove it again
- keeps the photo dialog open when saving fails, and refuses what is not a picture
- offers another try when the profile cannot be loaded

</details>

#### `web/src/features/profile/account.test.ts`

**What it checks:** Saving the profile, changing the password, and the message when a backup fails.

**Case IDs:** UT-WEB-018.

**Run it by hand:**

```bash
cd web
npx vitest run src/features/profile/account.test.ts
```

#### `web/src/shared/api/errorSentence.test.ts`

**What it checks:** The sentence a person sees for each kind of failure.

**Case IDs:** UT-WEB-018.

**Run it by hand:**

```bash
cd web
npx vitest run src/shared/api/errorSentence.test.ts
```

#### `web/src/test/unsafe-dom.test.ts`

**What it checks:** No page writes HTML strings into the document: the lint rules refuse every way to do it, and no source file does.

**Tests:** 2. **Case IDs:** LINT-WEB-011.

**Run it by hand:**

```bash
cd web
npx vitest run src/test/unsafe-dom.test.ts
```

<details><summary>Every test in this file</summary>

- HTML strings: [LINT-WEB-011] the lint rules refuse every way to write one
- HTML strings: [LINT-WEB-011] no source file uses one

</details>

#### `web/src/test/static-checks.test.ts`

**What it checks:** The web static gates run inside npm test: TypeScript, Oxlint, ESLint and Prettier.

**Tests:** 4. **Case IDs:** LINT-API-015, LINT-WEB-008, LINT-WEB-009, LINT-WEB-010.

**Run it by hand:**

```bash
cd web
npx vitest run src/test/static-checks.test.ts
npx vitest run src/test/static-checks.test.ts -t "the TypeScript type check has no errors"   # tests whose name contains this text
```

<details><summary>Every test in this file</summary>

- web static checks: [LINT-WEB-008] the TypeScript type check has no errors
- web static checks: [LINT-WEB-009] the linter reports no errors and no warnings
- web static checks: [LINT-WEB-009] ESLint reports no errors and no warnings
- web static checks: [LINT-WEB-010] every source file is formatted by Prettier

</details>

### 4.6 Browser end-to-end tests (Selenium, `tests/e2e/`)

Real Chrome against a running stack: the API serving the built web app at `/`, with `APP_ENV=test`, a mail sink
(so the emailed code can be read back) and fake AI. Every step saves a screenshot to
`reports/e2e/<case id>/<nn>-<step>.png`, and axe-core scans each new page for accessibility problems.

Start the stack by hand, then run the tests:

```bash
cd web && npm run build && cd ..
docker compose -f compose.test.yml up -d --wait --build     # API on :8000 and the mail-sink API on :8001
.venv/bin/python -m pytest tests/e2e -v                      # headless desktop Chrome at http://localhost:8001
.venv/bin/python -m pytest tests/e2e --device mobile -v      # 390x844 phone, only tests marked mobile
.venv/bin/python -m pytest tests/e2e --headed --slowmo 300   # visible Chrome, slowed down (good for a demo)
.venv/bin/python -m pytest tests/e2e --a11y-gate             # also fail on serious accessibility findings
docker compose -f compose.test.yml down -v
```

Without Docker, `make verify-e2e` starts throw-away local APIs on the same ports and stops them afterwards. Selenium
Manager downloads the matching chromedriver by itself. Other ports: `--base-url http://localhost:9000`.

#### `tests/e2e/test_admin.py`

**What it checks:** In a real Chrome: the admin signs in with the secret word, finds a user, suspends them and exports the list as CSV.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** E2E-ADMIN-001, REG-021.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_admin.py -v                    # stack must answer at http://localhost:8001
.venv/bin/python -m pytest tests/e2e/test_admin.py -v --headed --slowmo 300   # watch it in a visible Chrome
.venv/bin/python -m pytest "tests/e2e/test_admin.py::test_admin_suspends_a_user_and_exports_the_list" -v
```

<details><summary>Every test in this file</summary>

- `test_admin_suspends_a_user_and_exports_the_list`: Admin suspends a user and exports the list (E2E-ADMIN-001, REG-021)

</details>

#### `tests/e2e/test_ads.py`

**What it checks:** In a real Chrome: the first ad, editing on the ad, verify then approve then download, an edit cancels approval, a price change is found by the checks, and a Bangla ad has readable Bangla on its picture (needs Tesseract with its Bangla data).

**Tests:** 6 test functions, 6 runs with parameters. **Case IDs:** E2E-AD-001, E2E-AD-002, E2E-AD-003, E2E-AD-004, E2E-AD-005, E2E-AD-006, REG-016.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_ads.py -v                    # stack must answer at http://localhost:8001
.venv/bin/python -m pytest tests/e2e/test_ads.py -v --headed --slowmo 300   # watch it in a visible Chrome
.venv/bin/python -m pytest "tests/e2e/test_ads.py::test_first_ad" -v
```

<details><summary>Every test in this file</summary>

- `test_first_ad`: First ad (E2E-AD-001)
- `test_edits_on_the_ad_are_kept`: Edits on the ad are kept (E2E-AD-002)
- `test_verify_approve_download`: Verify approve download (E2E-AD-003)
- `test_edit_cancels_approval`: Edit cancels approval (E2E-AD-004)
- `test_a_price_change_is_found_by_the_checks`: A price change is found by the checks (E2E-AD-005, REG-016)
- `test_a_bangla_ad_has_readable_bangla_on_the_picture`: A Bangla ad has readable Bangla on the picture (E2E-AD-006)

</details>

#### `tests/e2e/test_auth.py`

**What it checks:** In a real Chrome: sign-up waits for the emailed code, sign in and out, the same message for a wrong password or unknown email, disposable email refused, password reset.

**Tests:** 5 test functions, 5 runs with parameters. **Case IDs:** E2E-AUTH-001, E2E-AUTH-002, E2E-AUTH-003, E2E-AUTH-004, E2E-AUTH-006.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_auth.py -v                    # stack must answer at http://localhost:8001
.venv/bin/python -m pytest tests/e2e/test_auth.py -v --headed --slowmo 300   # watch it in a visible Chrome
.venv/bin/python -m pytest "tests/e2e/test_auth.py::test_sign_up_waits_for_the_emailed_code" -v
```

<details><summary>Every test in this file</summary>

- `test_sign_up_waits_for_the_emailed_code`: Sign up waits for the emailed code (E2E-AUTH-001)
- `test_sign_in_and_sign_out`: Sign in and sign out (E2E-AUTH-002)
- `test_wrong_password_and_unknown_email_get_the_same_message`: Wrong password and unknown email get the same message (E2E-AUTH-003)
- `test_disposable_email_refused`: Disposable email refused (E2E-AUTH-004)
- `test_password_reset`: Password reset (E2E-AUTH-006)

</details>

#### `tests/e2e/test_ad_page.py`

**What it checks:** Approve, download and share from the gallery; an edit and going back need a new approval.

**Tests:** 2 test functions. **Case IDs:** E2E-AD-009.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_ad_page.py -v   # stack must answer at http://localhost:8001
```

<details><summary>Every test in this file</summary>

- test_approve_download_and_share_from_the_gallery
- test_an_edit_and_going_back_both_need_a_new_approval

</details>

#### `tests/e2e/test_mobile.py`

**What it checks:** The whole journey at 390x844: every control reachable, no sideways scroll.

**Tests:** 1 test functions. **Case IDs:** E2E-MOB-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_mobile.py -v   # stack must answer at http://localhost:8001
```

<details><summary>Every test in this file</summary>

- test_the_whole_journey_on_a_phone

</details>

#### `tests/e2e/test_catalogue.py`

**What it checks:** A brand and a product are made with a picture, renamed, archived and restored on their own pages, on a computer and a phone.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** E2E-CAT-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_catalogue.py -v                    # stack must answer at http://localhost:8001
```

#### `tests/e2e/test_variants.py`

**What it checks:** A brief is filled in, three ads with reasons are made, one is picked, checked and opened in the editor, on a computer and a phone.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** E2E-AD-007.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_variants.py -v                    # stack must answer at http://localhost:8001
```

#### `tests/e2e/test_cutout.py`

**What it checks:** The background of a photo is removed in the browser with the real model, kept on the ad and taken back, on a computer and a phone. The photo itself stays as it was.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** none yet (proposed: E2E-AD-010).

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_cutout.py -v                    # stack must answer at http://localhost:8001
```

#### `tests/e2e/test_read_back.py`

**What it checks:** The browser reads the words of an English and a Bangla ad back with the real reader, on a computer and a phone.

**Tests:** 1 test functions. **Case IDs:** none yet (proposed: E2E-AD-011).

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_read_back.py -v                    # stack must answer at http://localhost:8001
```

<details><summary>Every test in this file</summary>

- `test_the_words_of_an_ad_are_read_back`: The words of an ad are read back

</details>

#### `tests/e2e/test_page_change.py`

**What it checks:** The same in a real browser: the animation is held still and the guide still closes.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** none yet (proposed: E2E-UI-TAP).

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_page_change.py -v                    # stack must answer at http://localhost:8001
```

#### `tests/e2e/test_scorecard.py`

**What it checks:** Words nobody can read are repaired with Fix on the page of a suggested ad, on a computer and a phone.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** E2E-AD-008.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_scorecard.py -v                    # stack must answer at http://localhost:8001
```

#### `tests/e2e/test_page_policy.py`

**What it checks:** Every page works in a browser that refuses inline styles, in both languages and themes, and nothing a page needs is refused.

**Tests:** 7 test functions. **Case IDs:** none yet (proposed: E2E-SEC-002).

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_page_policy.py -v                    # stack must answer at http://localhost:8001
```

#### `tests/e2e/test_i18n.py`

**What it checks:** Every page in English and Bangla shows no untranslated keys.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** E2E-I18N-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_i18n.py -v                    # stack must answer at http://localhost:8001
.venv/bin/python -m pytest tests/e2e/test_i18n.py -v --headed --slowmo 300   # watch it in a visible Chrome
.venv/bin/python -m pytest "tests/e2e/test_i18n.py::test_no_untranslated_keys_in_either_language" -v
```

<details><summary>Every test in this file</summary>

- `test_no_untranslated_keys_in_either_language`: No untranslated keys in either language (E2E-I18N-001)

</details>

#### `tests/e2e/test_regressions.py`

**What it checks:** The post text writes the price the same way the ad does.

**Tests:** 3 test functions, 3 runs with parameters. **Case IDs:** REG-004, UT-FMT-004, REG-045, REG-047, UT-IMG-006.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_regressions.py -v                    # stack must answer at http://localhost:8001
.venv/bin/python -m pytest tests/e2e/test_regressions.py -v --headed --slowmo 300   # watch it in a visible Chrome
.venv/bin/python -m pytest "tests/e2e/test_regressions.py::test_the_post_text_writes_the_price_as_the_ad_does" -v
```

<details><summary>Every test in this file</summary>

- `test_the_post_text_writes_the_price_as_the_ad_does`: The post text writes the price as the ad does (REG-004, UT-FMT-004)
- `test_a_hidden_added_text_is_there_after_a_reload`: A hidden added text is there after a reload (REG-045)
- `test_a_small_photo_is_refused_or_remarked_and_the_form_stays`: A small photo is refused or remarked and the form stays (REG-047, UT-IMG-006)

</details>

#### `tests/e2e/test_security.py`

**What it checks:** HTML or script typed into a product name is shown as text for the seller and the admin, never run.

**Tests:** 2 test functions, 2 runs with parameters. **Case IDs:** E2E-SEC-001, SEC-INJ-002.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_security.py -v                    # stack must answer at http://localhost:8001
.venv/bin/python -m pytest tests/e2e/test_security.py -v --headed --slowmo 300   # watch it in a visible Chrome
.venv/bin/python -m pytest "tests/e2e/test_security.py::test_html_in_a_product_name_is_shown_literally" -v
```

<details><summary>Every test in this file</summary>

- `test_html_in_a_product_name_is_shown_literally`: Html in a product name is shown literally (E2E-SEC-001)
- `test_stored_payloads_stay_inert_for_the_seller_and_the_admin`: Stored payloads stay inert for the seller and the admin (SEC-INJ-002, E2E-SEC-001)

</details>

#### `tests/e2e/test_session.py`

**What it checks:** When the session has ended, a page asks to sign in and opens again afterwards.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** none (E2E-AUTH-007 is proposed).

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_session.py -v                    # stack must answer at http://localhost:8001
```

#### `tests/e2e/test_smoke.py`

**What it checks:** After a deploy, against the live site: sign in with the smoke account and see the pages work. Needs SMOKE_EMAIL and SMOKE_PASSWORD.

**Tests:** 1 test functions, 1 runs with parameters. **Case IDs:** E2E-SMOKE-001.

**Run it by hand:**

```bash
.venv/bin/python -m pytest tests/e2e/test_smoke.py -v                    # stack must answer at http://localhost:8001
.venv/bin/python -m pytest tests/e2e/test_smoke.py -v --headed --slowmo 300   # watch it in a visible Chrome
.venv/bin/python -m pytest "tests/e2e/test_smoke.py::test_live_smoke" -v
```

<details><summary>Every test in this file</summary>

- `test_live_smoke`: Live smoke (E2E-SMOKE-001)

</details>

### 4.7 Postman collection (`tests/postman/AdBanao.postman_collection.json`)

The same flows as plain HTTP requests. On top of the checks in the table, every request checks for an `X-Request-ID`
header and an answer in under 2 seconds (60 seconds for Health, which may wake a sleeping free server), and sends the
CSRF token back on every change. Each folder
signs up its own fresh user, so folders run on their own. Requests named `Setup: ...` only prepare data.

Run it by hand:

```bash
make run                                   # API at http://localhost:8000, in another terminal
cd web && npm run test:api -- --env-var mail_url=   # whole collection without PM-AUTH-004, which needs the stack at :8001
cd web && npx newman run ../tests/postman/AdBanao.postman_collection.json \
  -e ../tests/postman/local.postman_environment.json --folder Ads      # one folder
```

In the Postman app: File > Import, pick the collection and `tests/postman/local.postman_environment.json`, select the
"local" environment, then Run collection (or open one request and press Send). The `Smoke` folder is read-only and is
what runs against the live site: `npm --prefix web run test:api:live -- --env-var smoke_email=... --env-var
smoke_password=...` (the smoke account lives only in your environment, never in a file).

#### Folder "Auth"

| Request | Call | Checks |
|---|---|---|
| PM-AUTH-001 Sign up | `POST /api/v1/auth/signup` | status 201; schema UserRead; session cookie set; email is the one signed up with, lower-case |
| PM-AUTH-002 Me | `GET /api/v1/users/me` | status 200; schema UserRead; email equals variable |
| PM-AUTH-003 Sign in wrong password | `POST /api/v1/auth/login` | status 401; schema ErrorBody; body has no stack trace or SQL |
| PM-AUTH-005 Sign out | `POST /api/v1/auth/logout` | status 204 |
| PM-AUTH-005 Me after sign out | `GET /api/v1/users/me` | status 401; schema ErrorBody |
| Setup: start a sign-up that emails a code (Auth) | `POST /api/v1/auth/signup` at `mail_url` | status 202 |
| PM-AUTH-004 Read the emailed code | `GET /test/mail/latest` at `mail_url` | status 200; the email holds a 6-digit code |
| PM-AUTH-004 Verify email | `POST /api/v1/auth/signup/verify` at `mail_url` | the code is accepted (201); schema UserRead |
| PM-AUTH-004 Me after verifying | `GET /api/v1/users/me` at `mail_url` | status 200; verified true; email equals variable |

#### Folder "Email policy"

| Request | Call | Checks |
|---|---|---|
| API-EMAIL-001 Disposable address refused | `POST /api/v1/auth/signup` | status 422; schema ErrorBody; code disposable_email; no session cookie (no account); message asks for a permanent address |
| API-EMAIL-002 Undeliverable domain refused | `POST /api/v1/auth/signup` | status 422; schema ErrorBody; code undeliverable_domain; no session cookie (no account) |
| API-EMAIL-001 Typo domain needs confirmation | `POST /api/v1/auth/signup` | status 422; schema ErrorBody; code email_typo; no session cookie (no account); suggests gmail.com |

#### Folder "Password reset"

| Request | Call | Checks |
|---|---|---|
| API-EMAIL-010 Forgot for an unknown address | `POST /api/v1/auth/password/forgot` | status 202; message says a link was emailed if an account exists |
| API-EMAIL-010 Forgot for a known address | `POST /api/v1/auth/password/forgot` | status 202; same answer for any address |
| API-EMAIL-011 Reset with a made-up token | `POST /api/v1/auth/password/reset` | status 400; schema ErrorBody; says the link expired or was used |
| API-EMAIL-011 Reset with a too-short password | `POST /api/v1/auth/password/reset` | status 422; code validation_error |

#### Folder "Catalogue"

| Request | Call | Checks |
|---|---|---|
| Setup: sign up (Catalogue) | `POST /api/v1/auth/signup` | status 201; schema UserRead |
| PM-CAT-001 Create brand | `POST /api/v1/brands` | status 201; schema BrandRead |
| PM-CAT-002 Duplicate brand | `POST /api/v1/brands` | status 409; schema ErrorBody |
| PM-CAT-003 Create product | `POST /api/v1/products` | status 201; schema ProductRead; price is 285.00 |
| PM-CAT-004 Invalid product | `POST /api/v1/products` | status 422; schema ErrorBody; error code present |
| PM-CAT-005 Upload photo | `POST /api/v1/products/{{product_id}}/image` | status 200; schema ProductImageResult; warnings is an array |
| PM-CAT-006 Readiness | `GET /api/v1/products/{{product_id}}/readiness` | status 200; schema Readiness; can_render true |

#### Folder "Ads"

| Request | Call | Checks |
|---|---|---|
| Setup: sign up (Ads) | `POST /api/v1/auth/signup` | status 201; schema UserRead |
| Setup: create brand (Ads) | `POST /api/v1/brands` | status 201; schema BrandRead |
| Setup: create product (Ads) | `POST /api/v1/products` | status 201; schema ProductRead; price is 285.00 |
| Setup: upload photo (Ads) | `POST /api/v1/products/{{product_id}}/image` | status 200; schema ProductImageResult; warnings is an array |
| PM-AD-001 Create ad | `POST /api/v1/products/{{product_id}}/ads` | status 201; schema AdRead; status draft |
| PM-AD-002 Get image | `GET /api/v1/ads/{{ad_id}}/image` | status 200; Content-Type image/png; body length > 10,000 |
| PM-AD-003 Edit headline | `PATCH /api/v1/ads/{{ad_id}}` | status 200; schema AdRead; headline updated; approved false |
| PM-AD-004 Verify | `POST /api/v1/ads/{{ad_id}}/verify` | status 200; schema VerificationRead; result verified; every check is verified, issue_found or cannot_verify; 10 checks |
| PM-AD-005 Approve | `POST /api/v1/ads/{{ad_id}}/approve` | status 200; schema AdRead; approved true |
| PM-AD-006 Download | `GET /api/v1/ads/{{ad_id}}/download` | status 200; Content-Disposition attachment; Content-Type image/png |
| PM-AD-007 Edit then download (edit) | `PATCH /api/v1/ads/{{ad_id}}` | status 200; schema AdRead; approval cancelled by the edit |
| PM-AD-007 Edit then download (download) | `GET /api/v1/ads/{{ad_id}}/download` | status 409; schema ErrorBody; code not_approved |

#### Folder "Security"

| Request | Call | Checks |
|---|---|---|
| Setup: sign up owner (Security) | `POST /api/v1/auth/signup` | status 201; schema UserRead |
| Setup: create brand (Security) | `POST /api/v1/brands` | status 201; schema BrandRead |
| Setup: create product (Security) | `POST /api/v1/products` | status 201; schema ProductRead; price is 285.00 |
| Setup: upload photo (Security) | `POST /api/v1/products/{{product_id}}/image` | status 200; schema ProductImageResult; warnings is an array |
| Setup: create ad (Security) | `POST /api/v1/products/{{product_id}}/ads` | status 201; schema AdRead; status draft |
| Setup: sign up a second user (Security) | `POST /api/v1/auth/signup` | status 201; schema UserRead |
| PM-SEC-001 Other user's ad | `GET /api/v1/ads/{{ad_id}}` | status 404; schema ErrorBody |
| PM-SEC-001 Other user's ad image | `GET /api/v1/ads/{{ad_id}}/image` | status 404 |
| PM-SEC-002 No cookie: me | `GET /api/v1/users/me` | status 401; schema ErrorBody |
| PM-SEC-002 No cookie: ads | `GET /api/v1/ads` | status 401; schema ErrorBody |
| PM-SEC-002 No cookie: brands | `GET /api/v1/brands` | status 401; schema ErrorBody |
| PM-SEC-002 No cookie: ad | `GET /api/v1/ads/{{ad_id}}` | status 401; schema ErrorBody |

#### Folder "Admin"

| Request | Call | Checks |
|---|---|---|
| Setup: admin account (Admin) | `POST /api/v1/auth/signup` | status 201 or 409 |
| PM-ADMIN-001 Admin sign-in | `POST /api/v1/auth/admin-login` | status 200; schema UserRead; role admin |
| PM-ADMIN-001 Overview | `GET /api/v1/admin/overview` | status 200; schema Overview |

#### Folder "Smoke"

| Request | Call | Checks |
|---|---|---|
| PM-SMOKE-001 Health | `GET /health` | status 200; schema Health |
| PM-SMOKE-002 Sign in smoke account | `POST /api/v1/auth/login` | status 200; schema UserRead |
| PM-SMOKE-002 List ads | `GET /api/v1/ads` | status 200; schema AdReadList |

## 5. Browser and live scripts (`scripts/`)

These are checks that run as plain scripts rather than pytest tests. Most need the API running: `make run` starts it
at http://localhost:8000 (add `SEED_DEMO=true` to the environment for the demo accounts), and `make seed` creates the
demo users on a running API.

| Check | What it checks | Run it by hand | In CI |
|---|---|---|---|
| `scripts/smoke_test.py` | Uses the running API like a user (sign up, brand, product, photo, ad, download) and prints one PASS or FAIL line per check | `python scripts/smoke_test.py http://localhost:8000` | `make verify-e2e` |
| `scripts/e2e_admin.py` | The admin console against a running API: secret-word sign-in, overview, users, suspend one throw-away user | start the API with `ADMIN_EMAILS=admin@demo.adbanao.test=banao-demo-secret`, run `python scripts/seed_demo.py`, then `python scripts/e2e_admin.py http://localhost:8000` | `make verify-e2e` |
| `scripts/seed_demo.py` | The demo accounts can be created, and a second run changes nothing | `python scripts/seed_demo.py http://localhost:8000` (twice) | `make verify-e2e` |
| `scripts/page_shots.py` | Opens every React page at several window sizes as the demo users: fits the window, no script errors; saves a picture of each | `make page-shots` (admin pages need `SHOTS_ADMIN_EMAIL`, `SHOTS_ADMIN_PASSWORD`, `SHOTS_ADMIN_SECRET`) | `page-shots` |
| `scripts/ai_smoke.py` | The deployed site writes ad text with AI, not the basic template | `python scripts/ai_smoke.py https://adbanao.onrender.com <email>` (asks for the password) | by hand after a deploy |
| `scripts/big_photo_check.py` | A 16-megapixel phone photo does not crash the server: upload, make an ad, edit it 5 times; watch Render's memory graph (goal under 450 MB) | `python scripts/big_photo_check.py https://adbanao.onrender.com <email>` | by hand after a deploy |
| `scripts/image_runtime_check.py` | The API Docker image with production settings against a throw-away PostgreSQL: migrations, pages, health, request ids, not root, demo accounts, uploads, unsafe settings refused | `make image-check` (Docker) | `backend-ci` docker-image |
| `scripts/check_image.py` | The built image can make outside calls (httpx is installed), tested with no network against a fake service | `python scripts/check_image.py --build` (Docker) | `make verify-security` |
| `scripts/check_start_scripts.sh` | The one-command start works on a fresh database | `make start-scripts-check DATABASE_KIND=sqlite` | `backend-ci` start-script |

The two live scripts (`ai_smoke.py`, `big_photo_check.py`) are themselves tested by
`backend/tests/integration/test_ai_smoke.py` and `test_big_photo_check.py` (section 4.3), and the golden-image,
mutation, evidence and traceability scripts by their tests in section 4.1.

## 6. Scanners and static gates

The case-by-case rules are in [lint-static.md](lint-static.md) and [security.md](security.md). How to run each by hand:

| Check | What it checks | Run it by hand |
|---|---|---|
| Ruff format and lint, docstrings | Python style, bugs, security rules (S), Google docstrings | `make lint`, or `.venv/bin/ruff check . && .venv/bin/ruff format --check .` |
| mypy strict | Python types in `backend/app` | `.venv/bin/mypy` |
| import-linter | Layers: api > services > adapters > domain; domain imports no framework | `.venv/bin/lint-imports` |
| TODO tags | Every TODO/FIXME names a task id | `.venv/bin/python scripts/check_todos.py` |
| TypeScript, Oxlint, Prettier | Web types, lint with no warnings, formatting | `cd web && npm run typecheck && npm run lint && npm run format:check` |
| Coverage gates | Backend 85% branch (95% for `app/domain`), web 80% | `make coverage`; `cd web && npm run test:coverage` |
| Traceability | Every due case has a test, every test a known case id | `make traceability`; preview a phase with `make traceability ARGS="--phase P2"` |
| Commit messages | Conventional Commits ending in a task id | `TITLE="feat(web): x (P4-12)" make commit-messages` |
| Lock files | `requirements*.txt` is the compiled form of its `.in` | `make lock-check` |
| Docs links | No broken links or anchors in the Markdown docs | `make docs-links` (lychee in Docker) |
| Golden images | Every ad size and template matches its approved picture | `.venv/bin/python -m pytest backend/tests/unit/test_golden_images.py`; after a wanted change `make goldens-review`, then `make goldens-approve REASON="why"` |
| Mutation score | At least 80% of code mutations in `app/domain` are caught by the tests (weekly) | `make mutation` (slow; Linux or WSL) |
| Semgrep, pip-audit, npm audit, osv-scanner | Code patterns and known-vulnerable dependencies | `make security-tools` once, then `make verify-security ARGS="--only semgrep"` (or `pip-audit`, `npm audit`, `osv`) |
| gitleaks | No secrets in the code or its history | `make verify-security ARGS="--only gitleaks"` |
| Trivy, Hadolint | The Docker image and Dockerfile | `make verify-security ARGS="--only trivy"` (Docker) |
| OWASP ZAP | Baseline and API scan of a running stack | `make verify-security ARGS="--only zap"` (Docker) |
| SonarQube | Code quality, reliability and security hotspots | SonarCloud runs on every pull request; locally `make sonar-up`, `make sonar-token`, `make sonar` |

## 7. Checks a person can do by hand in a browser

These repeat the most important automated journeys, for a demo or when something looks wrong. Use a private window.
Locally, start the API with `make run` (it serves the pages too) and open http://localhost:8000; online, open
https://adbanao.onrender.com and wait up to a minute the first time while the free server wakes up.

| Check | Steps | Expected | Automated by |
|---|---|---|---|
| Sign up with the emailed code | Home > Sign up, type a name, a real address and a password, press Sign up, open the email, type the 6-digit code | No account exists until the code is typed; the right code signs you in; a wrong code 5 times locks the attempt; Send again waits a minute | `tests/e2e/test_auth.py`, `backend/tests/api/test_api_signup_code.py` |
| Disposable or wrong address | Sign up with `x@mailinator.com`, then with `x@yaho.com` | The first is refused as a throw-away address; the second asks "Did you mean yahoo.com?" and goes on only if you keep it | `test_api_email.py`, `tests/e2e/test_auth.py` |
| Sign in and out | Sign in, open the dashboard, Sign out, press Back | After sign out the dashboard asks you to sign in again | `tests/e2e/test_auth.py` |
| Wrong password | Sign in with a wrong password, then with an unknown email | The same message both times (it does not say which was wrong) | `tests/e2e/test_auth.py` |
| Password reset | Sign in > Forgot password, open the email link, set a new password | The old password stops working, other devices are signed out, the link works only once and for 30 minutes | `test_api_email_links.py`, `tests/e2e/test_auth.py` |
| First ad | Create: add a brand, a product with a price and a photo, press Create my ad | An ad appears with the price exactly as typed; the note says if AI or basic text wrote the words | `tests/e2e/test_ads.py` |
| Verify, approve, download | On the ad, run the checks, press Approve, press Download | Approve is refused until the latest check passed; the download is a PNG of the ad | `tests/e2e/test_ads.py`, `test_api_ads.py` |
| An edit cancels approval | After approving, change a word on the ad | The approval is gone; Download is off until the ad is checked and approved again | `tests/e2e/test_ads.py` |
| Price change is caught | Change the product's price after making the ad, then run the checks on the ad | The check reports the price mismatch | `tests/e2e/test_ads.py`, `test_verify_ad.py` |
| Bangla | Switch the language to Bangla on each page | Every label is in Bangla; no raw keys like `create.title` show | `tests/e2e/test_i18n.py`, `locales.test.ts` |
| Script in user text stays text | Name a product `<img src=x onerror=alert(1)>` | The name shows literally; no alert pops up, also on the admin's view | `tests/e2e/test_security.py` |
| Another user's ad | Copy an ad's address, sign in as a second user, open it | "Not found"; the second user sees none of the first user's brands, products or ads | `test_ownership.py`, Postman "Security" |
| Admin console | Open `/admin`, sign in with an admin's email, password and secret word, search a user, suspend them, export CSV | The suspended user cannot sign in; the CSV opens with no formulas run; a normal user gets "forbidden" at `/admin` | `tests/e2e/test_admin.py`, `test_admin_api.py` |
| Security headers | `curl -sI http://localhost:8000/` | `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`; online also `Strict-Transport-Security` | `test_api_headers_csrf.py` |
| CSRF token | Signed in, open the browser's developer tools > Application > Cookies, delete `csrf_token`, then save a change | The first change is refused with a new token handed out; the next one goes through | `test_api_headers_csrf.py`, `csrf.test.ts` |
| Pages load without reloads | Click between Home, Create and Dashboard with the developer tools' Network tab open | Only data requests, no full page loads | `nav.test.ts` |
| Health | Open `/health`, then `/health/db` | `"status": "ok"` on both (`/health/db` answers 503 if the database is down) | `test_health.py`, Postman "Smoke" |

## 8. Keeping this page current

When you add or remove a test file, add or remove its block in section 4 (what it checks, how to run it, its tests),
and when you add a script, a row in section 5. A new test file must carry case ids from the start (catalogue row first,
then `@pytest.mark.tc(...)` or a `[ID]` test title), because `tests/traceability-baseline.txt` only shrinks.
