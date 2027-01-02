# LEFTOVERS: what is not done in tasks marked `done`

One block per finished task. Remove a line when it is done; name the task that will do it where known.

## P0 at a glance (2026-12-16)
- Local first (ADR 0013): every live check moved to P8. P0-02 and P0-06 done locally; P0-07 (local rehearsal) is the
  last P0 task and is the user's.
  Live items owned by P8: P8-07 (live AI smoke), P8-08 (live 16 MP check), P8-09 (PM-SMOKE-002, E2E-SMOKE-001),
  P8-13 (live P0-04 check, live rehearsal, "works on the deployed app" for every task).
- Still open for a human: the REG row for the email-verification test order, and REG-001 (live call: P8-07). The other wording was decided on 2026-12-29 (P8-15).
- Everything else below is owned by a later task, or is a note.

## CI to settle (before P8 starts, or before PR #203 is merged if that is sooner)
From 2026-12-30 work is pushed once per phase, and the agent does not wait for CI while P5-P7 are built (the user's decision). Failed or stuck checks are listed here.
- `osv-scanner` on 3ed2ea4 (P5-08) stays "queued": GitHub answered "Unknown Error" for the uploaded report. The scan itself passed
  in the `security` job, and the 18 other checks finished without a failure. It needs a run on a later commit, not a code change.
- blocklist.yml and backup.yml are not valid YAML: line 31 has `:all:` in a `run:` command without quotes. GitHub shows a failed run of
  0 seconds for each on every push, and neither the blocklist refresh nor the backup can start. Fix before go-live (P8-11).
- `verify` takes 20 to 22 minutes per database on GitHub: see whether it can be split.
- SonarCloud on PR #205 (5165e21, P5): one "bug", python:S5863 at backend/tests/unit/test_designed_ads.py:334. The test draws the same scene twice and compares the two; putting both in
  variables settles it, which edits an existing test without changing what it expects.

## General (not tied to one task)
- Render settings (GROQ_MODEL, GEMINI_MODEL, keys): P8-04. The keys in `.env` were seen in chat on 2026-12-16; rotate them
  (P8-03 at the latest). Optional any time: setting GROQ_MODEL=openai/gpt-oss-120b on Render fixes the old live site's AI
  text without deploying new code.
- Nothing is deployed by decision (ADR 0013); "works on the deployed app" is checked for every task in P8-13.
- docs/testing/README.md §7.1 rehearsal list items 1 (wake Render) and 6 (live checks) are live-only: they belong to P8-13.
  The local rehearsal list is in docs/agent/phases/P0.md P0-07. A human may want to mark this in §7.1.
- No `make` on this machine, and the Makefile uses `.venv/bin/...` (Linux/Mac paths), so it would not run on Windows
  anyway. Windows equivalents: `.venv/Scripts/python -m pytest`, `.venv/Scripts/python scripts/demo_tests.py`.
  `make verify*` targets do not exist yet: P1-12 (scripts/verify.py) should work on Windows too.
- PostgreSQL run: the user's own Windows service `postgresql-x64-18` holds port 5432, so `make test-pg` reaches it,
  not Docker's db (password fails). Workaround used: a throwaway `postgres:19` container on port 55432 and
  TEST_DATABASE_URL=postgresql://adbanao:adbanao@localhost:55432/adbanao_test (559 passed). P1-13 can make the port
  configurable.
- 4 S3 storage tests skip without S3_TEST_ENDPOINT (not P0; P1-13 test infrastructure).
- Local start on Windows (2026-12-16): docker-compose.yml db port is now `${DB_PORT:-5432}`; this machine uses DB_PORT=5433
  (its Windows PostgreSQL 18 holds 5432). psycopg on Windows hangs ~4.5 min connecting to a stopped database unless
  `connect_timeout` is set; worked around in `.env` (`?connect_timeout=5`). Since P2-13 the default is 10 seconds. Run guide: docs/archive/36-run-locally-and-check-the-database.md.

## P0-01 Default Groq model
- Real AI calls made locally on 2026-12-16 (both providers OK via providers_from_settings; Gemini id confirmed in
  the keyed model list). Full local AI smoke is P0-02; live call is P8-07.
- REG-001 (docs/testing/regression.md) still `open`: the log line at start-up is built (P5-01), the live call is P8-07.
  Humans close REG rows.
- docs/progress-report.md and CHANGELOG.md still name llama-3.3 (historical text; left as is).

## P0-03 Minimal server approval
- `backend/app/schemas/ads.py` unchanged: the existing `AdRead.approved` is enough; `approved_at` is not in the API.

## P0-05 Hide background removal
- "Button absent when flag off" is enforced in create.ts renderCut(), but no test renders the live create page
  (legacy @ts-nocheck file) and the P0 Selenium suite has no cutout check; belongs in P1-15.
- Switched on by P5-16 with another model (ADR 0055).

## P0-04 Verification and approval in the create page
- Proven in unit tests (adsApi.test.ts) and, end to end, by E2E-AD-003/004 (headed and headless); live try is P8-13.
- The create page runs the server check after every autosave (cheap, no AI), so each edit adds an `ad_verified` event.
- The old local "Risky claim" Fix-it shortcut is kept next to the server's list (it can duplicate the claims check).

## P0-02 AI smoke (done locally 2026-12-16)
- Local API (SQLite, real keys, AI_FAKE off): `source: gemini`; with GEMINI_API_KEY blanked: `source: groq`. Live run: P8-07.
- First run failed for the wrong reason: the smoke brand name `AI smoke <YYYYMMDD-HHMMSS>` was quoted by the models and
  the grounding check calls a 14-digit run a phone number. Fixed in the script (letters-only tag) with a test
  (test_ai_text_that_names_the_brand_passes).
- Gemini answered 503 (overloaded) on the first run; Groq covered it after the fix. Transient; nothing to change.

## P5-02 Contacts in AI text (done 2026-12-29)
- Done in P5-06: `Facts.contacts` holds the WhatsApp number and page name of the brand. The prompt does not name them.
- A link without `http` or `www.` that nobody entered ("other-shop.com") is not found by the check; it was so before P5-02 and no case asks for it.
  Owner: P6-01 (rule engine); needs a proposed case.

## P5-03 Bangla rendering (done 2026-12-29)
- A person has to look at the 11 new Bangla pictures in backend/tests/goldens/render/ (P8-15, point 1); the agent approved them by eye.
- Hind Siliguri is used by the font pairs of designed ads (P5-11). Tesseract misreads some of its conjuncts, so it has goldens only.
- `MissingLettersNotice` stays in the editor but never shows, because the spec now lists fonts with "bn". It can be deleted with its test in renderSpec.test.tsx, which needs the user's yes.

## P5-04 Playbook (done 2026-12-29)
- A person has to review playbook v1 (P8-15, point 4): the segments, the layouts and the Bangla. The agent wrote what the plan does not give: font pairs, all
  colour values, places and sizes of the layouts, limits for reading levels, and most Bangla labels.
- The plan's Bangla button for "restock" had a typing mistake; the playbook says "এসেছে".

## P5-06 Brand profile (done 2026-12-30)
- Vision, traits, style, font pair, and words to use or avoid are only stored. Suggested ads follow them (P5-10, P5-15), the texts of today's create page do not.
- `brands.fonts` and its API field have no use any more. Removing them changes the approved cases UT-SCH-002 and UT-SCH-005, so the team has to decide.
- The API still takes 12 colours in each list (UT-SCH-002); only the form stops at five in all, and ads use the first five.
- Edited existing tests, allowed by the user (2026-12-30, for P5 to P8): two migration tests assumed that the schema stops at 0053. No expected result changed.

## P5-07 Audiences and briefs (done 2026-12-30)
- The rules that read a text without an AI know a short list of words; the numbers are under P5-09.
- The last day of an offer is never read from the words; the person picks it.
- The groups, goals and occasions have the playbook's names in the locale files too; nothing compares the texts.
- Edited existing tests, allowed by the user (2026-12-30): the new address in API-RATE-001 and UT-WEB-009, and the two tables in test_tenancy.py. No expected
  result changed for what was there.

## P5-08 AI budgets in the database (done 2026-12-30)
- Backgrounds are not in the Cloudflare count; since P5-14 they have one of their own (`cloudflare_paintings`).
- No page shows the counts. `AiRouter.used_today` reads them.
- Old days are never deleted: at most four small rows a day.

## P5-09 Evaluation harness, first part (done 2026-12-31)
- Run with Gemini and Groq on 2026-12-31, before the planner: every draft was valid at the first reply; of the copies 47 at the first and 3 after one repair;
  95 of 100 ads took less than 11.8 s. The AI read 182 facts correctly, missed 2 and got 19 wrong (11 of them offer words). By hand: `make evaluate ARGS=--real`.
- On the 50 briefs the plain rules read 128 facts correctly, miss 55 and get 8 wrong. Wrong ones: "cover" of a phone, laptop or video is taken for the banner
  format, "for the family at home" for family buyers, "new mums" for a new product. No task owns better rules; a person sees every value before it is saved.
- Today's copy step does not use the goal, the buyers or the offer words of a brief. Suggested ads do (P5-15); the create page still works without a brief.

## P5-10 Planner (done 2026-12-31)
- Measured with Gemini and Groq on the 50 briefs: 44 plans valid at the first reply, 2 after one repair, 1 made by the rules after bad replies, and 3 briefs got no
  answer from any service (the rules planned them). That is 46 of 47 answered briefs, 97.9%; counted over all 50 it is 92%. 95 of 100 ads took less than 15.1 s, the
  longest 22.8 s. The first run reached 89.4%: the prompt showed only part of the banned claims, and the repair did not name the phrase. The checks did not change.
- Read by the agent, not caught by any check: numbers written as words ("ত্রিশ পিসেরও বেশি" for a set of 32), brand names spelled in another way when they change
  script ("Khanti Ghaani", "Olka"), and soft claims without a fact ("fresh", "keeps your sleep peaceful"). P6-03 left them out (ADR 0058: too many false alarms); P6-12 (AI opinion) can advise. People rate the texts in P8-15.
- Edited existing tests, allowed by the user (2026-12-31): test_tenancy.py lists the new table and repository, test_evaluate.py the new step. No expected result
  changed for what was there. Both go into the text of PR #203 with the push of P5.

## P5-17 Hidden added text (done 2027-01-01)
- Choosing another size starts from the places of that size, so added texts go, shown or hidden (API-AD-006 expects it); Undo brings them back until the page is left. Keeping them is a product
  decision for the user.
- An ad saved earlier with a rude added text keeps it until its next change of places, which is then refused with the reason.
- Edited existing test, the only one in P5 whose expectation changed, because the task asks for the opposite: "hidden or empty extra texts are not saved" in features/editor/model.test.ts (no case
  ID) is "empty extra texts are not saved, shown or hidden" now. For the text of PR #203 with the push of P5.

## P5-16 Cutout (done 2027-01-01)
- To try on a real phone with 2 GB: the first download, the memory and the time. Also WebGPU on a real graphics card: here it ran only on one imitated in software (right picture, 33 seconds, so such
  a card is no longer used). Owner: P8-13. If a phone fails, `VITE_FEATURE_CUTOUT=false` hides the button (P8-04 has that decision).
- After the work the browser keeps about 300 MB for the page until it is closed: WebAssembly memory never shrinks. A worker that is ended would give it back; only worth it if the phone needs it.
- Safari cannot write WebP and sends a PNG; not tried, there is no Safari here.
- A person looks at cutouts of real photos in P8-15, point 1. Four pictures of the home page were tried: cake, headphones with a cable and cosmetics are good (the stand stays with the cosmetics); a
  shirt in a box lost its collar.
- The products page has no such button: a cutout is made in the editor.
- `tests/licence-exceptions.txt` has a new row: the npm package `@rmbg/model-u2netp` names no licence. Its model is, byte for byte, the one of U-2-Net (Apache-2.0), whose text is in
  web/public/licences/u2netp.txt. For the text of PR #203.
- Edited existing tests, allowed by the user (2026-12-30, for P5 to P8), set-up only: the new address in test_api_rate_limits.py (API-RATE-001), the new route's request and a cutout in the shop of
  test_tenancy.py (SEC-AUTHZ-001), and `cutout: false` in features/ads/testing/records.ts. New tests were added to adFlow.test.tsx, cutout.test.ts and test_serving_web.py. No expected result changed.
  They go into the text of PR #203 with the push of P5.

## P5-15 Suggested ads (done 2026-12-31)
- Only the rules and the stand-in AI were used here, no real painter (no Cloudflare key). A person looks at real suggestions in P8-15, point 1.
- Pictures of suggestions that nobody picked are really deleted only with `STORAGE_GC_DELETE=true` (default false, ADR 0029); switch it on at go-live. Owner: P8-04.
- The create page still makes ads without a brief. Whether it should lead into briefs is a product decision for the user.
- Badge and contact stay as they were when the price, the offer or the brand changes; the check then finds it, and the seller asks for new suggestions. The words of a badge cannot be typed.
- Leaving the page while the three are drawn loses only the waiting message: they are there when the seller comes back within a day.
- The job poller of the editor (adsApi.ts) and the new one (shared/api/jobs.ts) do the same; joining them would change adsApi.test.ts.
- A logo on a suggested ad can be moved and hidden, but not resized: its place has no letter size.
- Not deleted: `MissingLettersNotice` (see P5-03).
- Edited existing tests, allowed by the user (2026-12-30, for P5 to P8), set-up only: test_tenancy.py (the new table, ids and three repository methods), the new address in test_api_rate_limits.py
  (API-RATE-001) and app/routes.test.ts (UT-WEB-009), the new daily job in test_library_fill.py, and where test_api_jobs.py and test_api_render.py replace `render_scene` (it moved to
  services/drawings.py). testing/spec.ts of the editor has `arrangements`. The `db_session` fixture (tests/support/plugin.py) releases a rolled-back savepoint before the next one:
  they nested about 15,000 deep in the fuzz run, and with four more routes PostgreSQL had no room for their locks. No expected result of a case changed. They go into the text of PR #203 with the push of P5.

## P5-14 Library fill (done 2026-12-31)
- Two paintings were made for real on 2027-01-02 (see P6-11): one within the limits, one too bright for its dark theme. No whole night was run. The limits for tone and strong colours (app/rendering/picture_facts.py) were set with drawn pictures. Read `painted` and
  `kept` in the log of the first nights; if few are kept, the limits or the prompts need a change. Owner: P8-15, point 1.
- When a person's job waits, the job ends for that night and goes on the next evening.
- No page shows the library or takes a picture out; docs/07-operations.md has the SQL line.
- A new look or occasion in the playbook needs a motif in app/ai/planner/library.py; a test says so.

## P5-13 Backgrounds (done 2026-12-31)
- Painting for real works since 2027-01-02 (see P6-11 for what the paintings look like). Cloudflare's look at a picture answers 403 until the owner accepts Meta's licence; Gemini looks
  until then. The look for writing was tried, with Gemini on four pictures (two with small English and Bangla words): all right, 2 to 7 s
  each. Owner: P8-15, point 1.
- With plans made by rules, 8 of 150 backgrounds came from the library; it has three pictures, all light and for no occasion. P5-14 fills it.
- The create page's painter (moods) does not look for writing. Refusing there would need a decision for the case that no AI can look.
- Paintings have a count of their own since P5-14.

## P5-12 Post text (done 2026-12-31)
- The basic Bangla description still has English digits ("মূল্য ৳285"), as UT-GEN-010 expects. It is on no picture and in no post.
- The limits of WhatsApp (700) and Reels come from public guides, not from the platforms' own pages.
- Edited existing tests, allowed by the user (2026-12-31): postText.test.ts (3: hashtags, delivery line), post.test.ts (1: ৳ first), test_ads_scene_contract.py (3: Bangla digits on
  a Bangla ad) and the xfail mark of REG-004. They go into the text of PR #203 with the push of P5, with the "head" line of the migration test for 0058.

## P5-11 Archetypes and compositor (done 2026-12-31)
- Measured with Gemini and Groq on the 50 briefs, all three variants drawn: 48 of 50 plans valid at first or after one repair (96%), no ad failed, 95 of 100 took less than
  6.3 s (longest 7.9 s). Drawing three variants takes about 0.3 s on this computer.
- A square photo loses its top or bottom in wide photo slots ("Hero product" on Instagram: 76 x 40%), and the product can be cut. A cutout is shown whole (P5-16); for
  normal photos version 2 of the playbook needs higher slots. Owner: P8-15, point 4.
- A slot without content stays empty, and a short headline leaves room under it. Moving pieces up would need rules for each arrangement. Owner: P8-15 (rating), if people mind.
- A person has to look at the 33 new pictures (P8-15, point 1); the agent approved them by eye.

## P5-05 Palette engine (done 2026-12-29)
- The red of Victory Day becomes light, almost pink, on its green, because red and green are equally dark. Other colours need playbook version 2 (P8-15, point 4).
- The engine makes sure of colours only. Behind the words of a designed ad a scrim does the rest (P5-11); P6-02 checks the sampled pixels.

## P0-06 Memory check (done locally 2026-12-16)
- API image (backend/Dockerfile) with --memory=512m --memory-swap=512m, Postgres 19, STORAGE_BACKEND=database,
  APP_ENV=development (so the cookie works over http): idle 72 MB, peak 179 MB (cgroup memory.peak), 0 OOM kills, no 5xx
  over upload + create + 5 edits. Live run with Render's graph: P8-08.
- Found: an image built on Windows did not start (`exec ./docker-entrypoint.sh: no such file or directory`) because
  core.autocrlf=true gave every .sh file CRLF endings. Added `.gitattributes` (`*.sh text eol=lf`) and converted the 6
  working copies (no content diff). Linux CI and Render were never affected.
- On Windows, `docker exec ... cat /sys/...` from Git Bash needs MSYS_NO_PATHCONV=1 (path rewriting).

## P0-08 Postman collection v1
- Live Smoke: PM-SMOKE-001 green against https://adbanao.onrender.com (woke in 32.7 s). PM-SMOKE-002 (a P1 case,
  built early) skips itself until smoke_email/smoke_password are passed with --env-var.
- PM-AUTH-001 says `email_verified` false; the API has `needs_email_verification` instead (and mail is off locally),
  so the case says that now (approved 2026-12-29).
- Collection JSON was generated by a one-off script (not in the repo); edit the JSON or in Postman from now on.
- htmlextra report loads CSS from CDNs (unstyled offline); `reports/newman/cli.txt` and JUnit open offline.
- No CSRF token handling yet (CSRF is P2).

## P0-09 Selenium smoke suite
- E2E-AUTH-001 minimal: no mail sink (P3), so no code step and no "email confirmed" toast; after sign-up the app
  stays on home (closes the frame), so the test opens the dashboard via the header link and checks the name there.
- E2E-AD-001 vs P0-04: the page now checks the ad right after saving, so its status becomes "verified". The test
  checks the server's answer to "create ad" (status draft) and then the check of the page; the case says so since 2026-12-29.
- E2E-SMOKE-001 skips unless SMOKE_EMAIL/SMOKE_PASSWORD are set (live only). No axe-core accessibility check yet,
  no mobile run, no Allure (P1-15). Chrome only.
- Added `AI_FAKE=true` (FakeProvider, refused in production) so E2E shows AI-labelled text without keys; also
  implements API-PROD-007 early.

## P0-10 Demo test command and evidence bundle
- "Unit" = backend/tests/unit; "API" = backend/tests/integration. Top-level backend/tests/*.py (admin creds, free port)
  are not in the demo run.
- Found a test-order bug: test_email_verification.py uses the app without start-up and relies on tables left by
  earlier files. My new fixtures dropped them; fixed in my fixtures (recreate tables). Proposed regression row for
  docs/testing/regression.md (humans; REG-002 is taken, next free id is REG-008): "email verification tests need
  tables created by other files".

## P0-07 Rehearsal (status: todo, rescoped to local)
- Human task on the local stack; checklist in docs/agent/phases/P0.md P0-07 (live items: P8-13).
- Headed `scripts/demo_tests.py` already green locally on 2026-12-16 (unit 356, API 191, Newman 87, Selenium 5+1 skip).

## P1-05 Coverage (done 2026-12-16)
- No catalogue case IDs for the coverage gates (only docs/testing/README.md "Gates"); humans may add one (e.g. a
  LINT or UT row) so traceability covers them.
- Web gate measures src/features and src/shared only; both are empty, so it reports Unknown (0/0) and passes until P4.
  The rest of src (legacy excluded) is at 70% statements: main.tsx, router.tsx, i18n.ts have no tests.
- npm audit on web/: 22 findings (1 critical, 13 high), all in the newman/postman tree (P0-08), none from
  @vitest/coverage-v8. Invariant 10 is not met today; P1-17 adds the npm audit gate and must resolve them.

## P1-06 Dependency hygiene (done 2026-12-16)
- Lock files now carry uv's header (Renovate's pip-compile manager needs it and rejects `--no-header`, `-o` and
  options without `=`); bodies unchanged. One command in scripts/compile_locks.sh for `make lock` and the CI lock job.
- Renovate PRs end with `(P1-06)` so they pass check_commit_msg.py; P8-03 turns the app on and checks the first PR.
- Validated with renovate@45 `--strict` on Node 24.16: passes, with warnings that Node is below Renovate's ^24.22.3
  and RE2 is unusable (regex checks fall back to RegExp). Re-run `make renovate-check` on Node 24.22+ or 26.
- pre-commit pins ruff v0.16.9 while the lock has ruff 0.17.6; Renovate's "ci tooling" group will propose the bump,
  and P1-09 aligns hooks with make targets.
- No catalogue case for the Renovate config; SEC-DEP-001 (pinned, hashed installs) belongs to P1-17.

## P1-07 Docs consolidation (done 2026-12-16)
- Five demo docs (20, 21, 23, 31, 35) stay in docs/ until after the 17 Dec review (owner decision); their links to moved
  files now point into archive/. Moving and merging them is P1-24.
- Rewritten as current facts, checked against the code. Corrected on the way: auth is scrypt + session cookie (old
  security doc said provider + JWT); OCR is not built; post text is plain browser code, not AI; ownership confirmation
  and restricted-product warning are not built (marked planned).
- ADR 0007 and 0008: only the link to their source proposal changed (to ../archive/); decisions untouched.
- Retired scripts moved unchanged to scripts/archive/ (update_tracker, export_jira_csv, create_github_issues);
  23-team-roles.md still mentions `scripts/export_jira_csv.py` and jira-import.csv (both archived) until P1-24.
- lychee 0.24.2 offline with anchor checks; excludes docs/archive, docs/agent, docs/testing, CLAUDE.md (untracked or
  frozen). Tracked docs mention docs/agent and docs/testing only as code spans, never links, so CI cannot break on them.
- docs/agent/TASKS.md is the only tracker but is untracked, so team members who clone cannot see it (FOR_TEAM_MEMBER.md
  says the owner keeps it). Owner may want to decide whether to track it.

## P1-08 Docstrings and TODO markers (done 2026-12-16)
- D1 removed from the global ignore; 221 docstrings in backend/app and 18 in backend/alembic (env.py, upgrade and
  downgrade; no schema change). scripts/ keep D1 ignored under TODO(P1-20).
- check_todos.py checks task ids against docs/agent/TASKS.md, which is untracked: in CI it can only check the form
  (it prints a note). Tracking the ledger, or a tracked list of ids, would close that gap.
- A marker is the capital word followed by space, colon, bracket or end of line, so prose that names the markers
  needs backticks (`TODO`). Markdown files are skipped; docs describe the convention.
- LINT-PY-005 (no bare broad except, BLE001) is not part of P1-08 and is still open; no task row names it yet.

## P1-11 (traceability)
- docs/testing/ and docs/agent/TASKS.md are untracked, so scripts/traceability.py cannot run on GitHub CI until they are
  tracked (or CI gets a copy); not added to a workflow yet. P1-12 puts it in the `verify` stage.
- `vitest list --json` was not run (no Node on the Linux machine used); the checker fell back to scanning the test files.
  Confirm the list path on Windows; the matrix should be the same.
- 452 legacy tests in 49 files sat in tests/traceability-baseline.txt then (11 files since 2026-12-29, P8-16). `--phase P1` preview: 193 cases due, 33 with tests.

## P1-12 (verify runner)
- Pending steps until their tasks: Schemathesis (P1-14), compose.test.yml stack (P1-15), Semgrep/pip-audit/osv/npm audit/
  gitleaks/Trivy/Hadolint/ZAP (P1-17), evidence site (P1-18). Their commands in verify.py are placeholders to refine there.
- Not run on PostgreSQL (no Docker on the Linux machine used): the full stage's Docker path (`docker compose up -d --wait
  db`, create adbanao_test) is untested.
- Web steps were checked on a Linux copy of web/ (scratch npm ci); web/node_modules is the Windows install. Run
  `make verify` on Windows once.
- E2E-AUTH-002 timed out once (first run, while Selenium Manager downloaded Chrome; 78 s vs 20 s), then passed twice.
  Not reproduced, so no REG row; watch it (P1-19 flake detector).
- CI workflows still call tools directly; P1-09 switches them and pre-commit to make targets.

## P1-13 (test infrastructure)
- db_session rollback is proven on SQLite only; no PostgreSQL here (no Docker, no local server). Run
  `make verify` with Docker once (IT-INFRA-002 says PostgreSQL and SQLite).
- Verify cell "fixtures used by 3 suites": today unit and integration use them; backend/tests/api (P1-14) is the third.
  The e2e local stack does not switch MAIL_SINK on yet: that turns email verification on, and E2E-AUTH-001's code
  step comes with P1-15 (compose.test.yml with MAIL_SINK=file, DNS_FAKE, OAUTH_FAKE_IDP).
- DNS_FAKE and OAUTH_FAKE_IDP env flags are not wired into the app: there is no real DNS check or OAuth sign-in yet
  (P3). The fakes keep the interface P3 should implement (resolver `mx`/`a`; standard OIDC endpoints).
- Legacy integration tests still create/drop all tables per test (now on tests.support.plugin.shared_engine since P2-01);
  moving them onto db_session/model_factories is part of P1-25 or the P2 refactors, not done here.

## P1-14 (API suite and Schemathesis)
- The API suite and the fuzz run were proven on SQLite only (no Docker here). Run `make verify` once with Docker.
- UT-IMG-006 (phase P1, no test yet) rejects product photos under 600 px, but the app only warns and
  `test_low_resolution_warns_but_is_accepted` locks that in. Logos now refuse under 64 px (REG-013). Ask the user which
  rule wins for product photos before UT-IMG-006 is implemented. Settled in P5-18: refused under 320 px, a warning below 600 px.
- REG-009 is fixed at the API edge (`UtcDateTime` in app/schemas). SQLite still hands naive datetimes to the code, which
  is why deps/auth/admin have `_aware`/`_utc` helpers; a UTC-aware column type in app/db would remove them (P2 refactor).
- OpenAPI documents errors as `422` and `default` (ErrorBody). Listing each real status per route (401/403/404/409/413/
  429/503) would make status_code_conformance stricter; still open after P2-14, best done with P4-02.
- Starlette warns that its TestClient on httpx is deprecated (wants httpx2); harmless today, revisit when upgrading.

## P1-15 (Selenium framework and compose.test.yml)
- compose.test.yml was never run (no Docker here); verify-e2e used throw-away local APIs. Run `make verify-e2e` once
  with Docker. There is no web container: the API serves web/dist.
- DNS_FAKE and OAUTH_FAKE_IDP are not in the stack yet (P3, with the sign-up domain checks and Google sign-in).
- The Newman stack (:8000) keeps email off for good: PM-AUTH-001 expects 201 at once. PM-AUTH-004 runs at :8001 (P3-18).
- E2E-AD-005 changes the price through the API, since there is no product edit page yet (P4-08).
- page_shots.py and visual_match.py stay developer tools (Selenium), not catalogue tests. page_shots needs the
  SHOTS_ADMIN_* variables for the admin pages. Their old typing gaps (mypy) are left for P1-20.
- The CI end-to-end job now runs the Selenium suite (desktop and mobile) and was not run on GitHub yet (local first).

## P1-16 (Postman framework)
- The CI `end-to-end` job's Newman step (ci environment, seeded demo admin) was simulated locally, not run on GitHub.
- `scripts/postman_schemas.py --check` is not a verify step; drift shows up only when Newman fails. Wire it into
  `make verify` if schema drift becomes a problem (needs a LINT case from the user).
- The OpenAPI-made schemas check required fields and types but not values such as `status` enums (OpenAPI types them
  as plain strings); the requests check the values they care about in separate tests.
- PM-AUTH-004 (verify email through the mail sink) is done in P3-18; only that case runs at the mail-sink stack (:8001).

## P1-17 (security pipeline)
- `make verify-security` passed once with Docker (2026-12-17 09:38): all 12 steps, Trivy and both ZAP scans included.
  The compose project rename (REG-019) and DB_PORT fix (REG-020) came after; the e2e stage was not re-run on the
  renamed compose stack (Docker stopped). Run `make verify-e2e` with Docker once.
- `make verify` on PostgreSQL could not be completed: another session (P1-22) was changing the tree at the same time
  (collection errors in its email tests, an E501 in its test_runtime_lock.py). Re-run when that work settles.
- Docker here has no buildx: security_gate.py then builds the image from a staged copy of what
  backend/Dockerfile.dockerignore allows. `docker compose up --build` still needs buildx (`sudo pacman -S docker-buildx`).
  The socket ACL from `setfacl` resets when Docker restarts; joining the `docker` group is the lasting fix.
- Dockerfile now runs `apt-get upgrade` (Debian security fixes ahead of the base image; Trivy found 11 fixable highs).
- ZAP API scan: the OpenAPI document given to ZAP leaves out sign-out, password change and admin sign-out (they ended
  the scanner's session); those routes are covered by the API suite. CSRF (P2) will need the X-CSRF-Token too.
- Accepted exceptions (docs/testing/security.md): zap 10038/10020 (headers) expire 2027-01-31 with P2-12; mcp, wcmatch,
  faker (dev-only) 2027-03-17; LegacyPage innerHTML and zap 90003 (SRI) 2027-03-31 with the P4 rewrite.
- npm overrides lift newman's sub-dependencies; faker stays at 5 (newman needs its API). Re-check when newman updates.
- Semgrep pulled older click, jsonschema and openapi validators into the dev lock (its own pins); runtime lock unchanged.
- Hadolint publishes no checksums: the pinned sums were taken from the downloaded binaries (trust on first use).
- frontend/ (still served at /) got the same postMessage origin fix as web/.
- security.yml and the SARIF upload have not run on GitHub (local first).

## P1-18 (evidence site)
- New tool (user OK 2026-12-17): Allure 3 (`allure` 3.34.1, Apache-2.0, ~54 MB with plugins; tree MIT/Apache/ISC/BSD/
  BlueOak/PSF) in tools/allure/ with a lockfile; `make evidence-tools`. Its "awesome"/"classic"/"dashboard" plugins embed
  Google Analytics; only "allure2" honours ALLURE_NO_ANALYTICS, and the site build fails if any page has a tag.
- New cases LINT-ALL-020/021 added to docs/testing/lint-static.md with the user's OK.
- Newman htmlextra loads Bootstrap/jQuery/DataTables from CDNs: the site holds an offline copy with those tags and its
  scripts removed (all sections expanded, unstyled). reports/newman/index.html stays the original.
- Checked on Linux without Docker (2026-12-17): `make evidence` built the site; every page opened in headless Chrome with
  the network off. Not checked: Windows (`allure.cmd` path), the evidence.yml workflow (runs on `main`, after P8-02),
  a site with Trivy/ZAP results (Docker daemon was down). Allure history lives in reports/allure-history.jsonl locally;
  CI keeps none until P8-10 publishes the site.
- Found, not fixed (other tasks): gitleaks SEC-SCAN-005 flags `curl -u` in scripts/sonar.sh:32,34 (emergency T1); Selenium
  E2E-AD-002 and E2E-ADMIN-001 failed once with StaleElementReferenceException, passed on rerun (flake policy: P1-19);
  web coverage measures 0 files because web/src/features and web/src/shared do not exist yet (P4).

## P1-19 (regression proofing)
- User OKs (2026-12-17/18): mutmut 3.10.0 in the dev lock (~30 MB with libcst/textual); cases LINT-ALL-022 (flaky)
  and LINT-ALL-023 (mutation) added to docs/testing/lint-static.md.
- Mutation gate built but red: 65.6% killed on 2026-12-18 (1580/2409; 825 survived) -> P1-26. The weekly workflow
  fails until then. mutmut runs from backend/ (backend/setup.cfg + mutmut-pytest.ini): run from the root, the
  mutants were named backend.app.* while tests import app.*, and mutmut stopped with 0 checked.
- Golden images: the 20 goldens were approved by the agent after an eye check ("team review pending" in
  backend/tests/goldens/APPROVALS.md).
- REG-004 is an E2E test (the post price is built in create.ts from the typed text; no unit seam until P5-12). REG-003
  measures RSS on Linux and Windows only (skips elsewhere). REG-005/006/007 are strict xfails for P3-09/P3-04/P2-04.
- web/src/legacy/pages/create.html: data-testid="post-text" added for REG-004; web/dist rebuilt on Linux.
- Flaky rerun covers pytest steps only (backend, Schemathesis, Selenium); Vitest and Newman have no rerun.
- Not checked: Windows (pytest plugin path, REG-003 RSS via psapi), mutation.yml on GitHub.
- The REG workflow lives in docs/08-testing.md; docs/testing/regression.md (humans) only states the rule.
- REG-021 added and fixed by the agent (team to confirm the row): E2E-ADMIN-001 mobile stale rows in the admin search
  wait (tests/e2e/pages/admin.py). The new flaky rerun showed it fails again on rerun, so it was a real bug.
- Last runs 2026-12-18 (Linux, no Docker): verify-fast PASS, verify PASS (856 backend, 58 Schemathesis, traceability
  12/12), verify-e2e PASS twice; make mutation FAIL 65.6% (P1-26).

## P1-09 (hooks and CI use the same commands)
- pre-commit runs `make verify-fast` (ruff and check-todos hooks removed; verify-fast covers both). Not run through
  pre-commit itself: pre-commit is not installed in venv/ here (make setup installs it into .venv). On this shared
  checkout set ARGS="--web ~/.cache/adbanao-web-linux/web" in the environment; on Windows the hook needs GNU make.
- Workflows not run on GitHub (local first). Every job now installs tools and calls make targets only; the targets were
  run locally: verify (PostgreSQL, first time since P1-02), verify-fast, verify-e2e (compose), image-check (18 checks),
  lock-check, commit-messages, docs-links, s3-test-server (S3 tests now run locally too), page-shots' API start.
- verify-e2e on compose is red for reasons outside P1-09: (1) P1-27, Newman and Selenium share the compose database;
  (2) scripts/e2e_admin.py expects 401 after a suspension, but the uncommitted emergency change in api/v1/admin.py
  keeps the sessions and answers 403 "suspended" (the old CI job would fail the same way).
- traceability (make verify) and the security exceptions gate read docs/testing/, which is untracked, so they fail on
  GitHub until docs/testing reaches CI (owner decision; the exceptions step already had this problem in security.yml).
- No catalogue case checks "every workflow run step is a make target"; LINT-ALL-024 proposed to the user.
- lychee.toml now also excludes venv/ (third-party package docs in the Linux environment broke make docs-links).

## Ledger reconciled with the repo (2026-12-24)
Much work merged under the label "P4-12" (39 PRs) or ahead of its dependencies. Rows were moved to match the code:
- P2-12 done: SEC-HDR-001 and SEC-CSRF-001 tagged and passing (backend/tests/api/test_api_headers_csrf.py, 22 tests).
  Checked again on 2026-12-25 after P2-01..11; the 500 answer now carries the headers too. PR #165 merged with its `parity` check failing; that check was
  removed in #195, and the follow-up #186 passed every check.
- P4-12 wip: frontend/ removed (#196), old page copies and pixel checks removed (#195). Left: web/src/legacy/
  (pages/, shell.css, compat.css), LEGACY_PAGE_REDIRECTS in backend/app/main.py, SPA still mounted at /next, not /.
- P4-13 / P4-14 new rows: notifications and problem reports were built without their own catalogue cases; the team
  had to add cases (invariant 9). Done: approved on 2026-12-29 (API-NOTIF, API-REPORT, UT-WEB-045 and 046).
- P7-03 wip: route splitting, caching and compression (#167), keep-warm ping (#191); no Lighthouse check yet.
- P7-09 wip: privacy and terms pages in en and bn (#155, #188), backup download, restore and self-delete on Profile
  (#187, #189, #199). No workspaces yet, so no workspace erasure (P3-03).
- Docs say Supabase and Gmail where the phase files say Neon and Brevo (#178, #169): plan drift for the user to settle.

## P2-01 App factory wiring
- Test apps (tests.support.plugin.make_app) override `get_app_settings` with the live `get_settings`, so env-changing
  fixtures keep working; drop it when fixtures build Settings explicitly (not done in P2-02; with P1-25's test move).
- No catalogue case covers the wiring itself (no import-time engine, dependencies read app.state); the existing suite is the
  oracle. Proposed rows IT-APP-001 to 003 are in P1-25-proposed-cases.md.

## P2-02 Settings and catalogues
- `Settings` still accepts and returns the old flat names (`Settings(ai_fake=True).groq_model`) for tests and scripts;
  drop the fallback when they use the groups (P1-25 test move). Old environment names stay (host settings use them).
- tests/unit/test_mail.py: the `_settings` stand-in now has the nested shape (`email_enabled` plus a `mail` group);
  setup only, no assertion changed.
- The web app keeps its own TypeScript copies of the catalogue lists until the generated client (P4-02).
- No catalogue case covers settings groups or the enums; the existing suite (UT-GEN-014, IT-MAIL-001, IT-INFRA-005,
  production-settings cases) is the oracle. Proposed rows UT-CFG-002, UT-CFG-003 and UT-CAT-001 are in P1-25-proposed-cases.md.

## P2-03 Unit of work and errors
- Error classes are named with an `Error` suffix (`NotFoundError`, ...) because lint rule N818 requires it; the AC's names
  map one to one. Extra classes for statuses already in use: `BadRequestError` 400, `PayloadTooLargeError` 413,
  `UpstreamError` 502 (ADR 0017).
- IT-UOW-002 (events after commit) needs AdService.approve: P2-05. Until then only the rollback path is tested.
- No service uses the UnitOfWork yet; routers still commit through `get_db` (P2-05..07 move them).
- `Repository[T]` has get/add/delete only; concrete repositories and eager loading are P2-04; tenant scoping P3-03.

## P2-04 Repositories
- The AC's five repositories sit in two modules: `repositories/users.py` (User, UserSession) and
  `repositories/catalogue.py` (Brand, Product, Ad). Queries are scoped by owner `user_id`; `workspace_id` scoping came with P3-03.
- Routers call the repositories directly until the services exist (P2-05..07); other SQL in routers (auth flows, brand
  name checks, admin `db.get(User, ...)` and aggregate stats) moves with those services.

## P2-05 AdService
- IT-UOW-002 passes (tests/integration/test_ad_service_events.py); the P2-03 notes on it and on "no service uses the
  UnitOfWork" are resolved for ads. Brands, products, auth and admin still commit through `get_db` (P2-06/07).
- The auth dependency (`get_current_session`) reads through the request session, so a transaction is open until the
  service's first block ends; the AI and storage calls themselves run with none open. Long AI calls become jobs in P2-08.
- `ai_background` kept its per-process daily counter; done in P3-09.
- Setup-only test edits: imports of `render_scene`/`check_choices` (now app/rendering/drawing.py) in three unit test
  files, the monkeypatch target `render_ad`, and REG-007's direct call of `list_ads` (now takes the service). No
  assertion changed.

## P2-06 CatalogueService
- No catalogue case names P2-06; the brand/product API and integration suites are the oracle. The prepared
  `IntegrityError` -> 409 path is tested under API-BRAND-002 (tests/integration/test_catalogue_service_conflicts.py) by
  making the commit fail; the real unique indexes and IT-DB-004 / REG-006 are P3-04.
- Done in P3-04: only a broken unique rule at a brand or product commit is reported as the name conflict.
- `image_error`, `screen_photo` and `NOT_CHECKED_MESSAGE` moved from api/v1/common.py to services/uploads.py.
- Uploads: the photo screen and storage write run between two transactions; the brand or product is checked again
  (owned, not archived) before the key is saved, so an archive in between wins and the stored file is left unused.

## P2-07 AuthService and AdminService
- No catalogue case names P2-07; the auth, email and admin suites are the oracle. Checked by hand as well: the OpenAPI
  document is unchanged, and 159 auth and admin requests on one seeded database got the same answers before and after.
- Not named in the AC, so still with SQL in the router: account.py (backup, restore, delete), notifications.py, reports.py
  (the person's side) and `get_current_session` in deps.py (deletes an expired session). The P2 exit gate (every route
  <= 15 lines, services own transactions) needs a task for them: P2-15.
- Setup-only test edits: the monkeypatch target `send_mail` is now app.services.auth (3 places); no assertion changed.
- An admin action's activity line is written after the change commits (ADR 0018): if that write fails, the change stands
  and only the server log says so. Decide in P3 whether admin controls need the line in the same transaction.
- Proposed case for docs/testing/integration.md (humans): "No email inside a transaction | sign-up, code and reset emails
  with a fake sender that looks at the session | no transaction is open when the sender is called".

## P2-08 Jobs
- UT-JOB-001, IT-JOB-001/002 and API-JOB-001/002 pass. "Result links ad version" is `ad_id` plus `content_hash` until P3-07
  gives versions an id.
- E2E-AD-001's recorder reads the finished ad from `GET /ads/{id}` since the page polls (user approved 2026-12-25; the
  expected result is unchanged).
- 202 only with `Prefer: respond-async` (ADR 0019): existing API tests and Postman read the ad from the 201 answer.
- `POST /products/{id}/generate-copy` still calls the AI inside the request. No page uses it; its result is text, not an ad.
- A job that dies between saving a new ad and finishing can leave a second draft (ADR 0019); P3-07.
- The AI background counter was still per process; done in P3-09.

## P2-09 Rate limiting
- UT-RATE-001, IT-RATE-001, API-RATE-001 and SEC-AUTHN-002 pass. The numbers beyond sign-in are the agent's (ADR 0020).
- Go-live (P8): on Render, send a made-up `X-Forwarded-For` and see whether the per-address limit still holds; if not, set
  `APP_CLIENT_IP_HEADER` (likely `CF-Connecting-IP`). render.yaml was not changed: production settings are the owner's.
- `POST /users/me/password` and account deletion check the current password without a limit; they need a signed-in session.
- Test stacks (compose.test.yml, demo_tests.py, page_shots.py, check_my_machine.sh) run with `APP_RATE_LIMITS=false`.
- Daily AI quotas that survive a restart: API-QUOTA-001 and SEC-RATE-001, done in P3-09.

## P2-10 Rendering hardening
- UT-RND-006 passes. 160 varied scenes and the golden images are pixel for pixel the same as before.
- An unreadable product photo fails the ad check (integrity, critical) and takes back an approval (user decision,
  2026-12-25). An ad approved earlier keeps its approval until it is checked again. Unreadable backgrounds and logos are only
  logged.
- `render_ad` and `render_scene` still return only the PNG bytes, because existing tests state that.
- `_fit` keeps six arguments (narrow Ruff exception in pyproject.toml): the UT-RND-001 test calls it that way.
- A request and the job worker can each draw one ad at the same time, so two at most (before: one).
- `domain/images.py` still treats damaged EXIF data as upright without a log line (allow-listed, not part of rendering).

## P2-11 AI router
- UT-GEN-011, UT-GEN-012 and UT-GEN-013 pass. No provider was called with a real key: the adapters follow the providers'
  documentation and are tested with fakes. A live check of OpenRouter and Cloudflare is owed at go-live (P8).
- Test changes approved by the user (2026-12-25): `openrouter.ai` in the SEC-SSRF-001 host list; four background tests patch
  `app.providers.backgrounds`; Privacy.test.tsx expects the corrected sentence about photos.
- Owner: accept Meta's licence for the Cloudflare vision model once (docs/05-ai-engine.md); until then Gemini checks photos.
- Done in P5-08: budgets are counted in the database. The Gemini budget (500) is a guess; set it from AI Studio.
- Backgrounds have their own limit per person and are not counted in the router's Cloudflare budget.

## P2-13 Health and observability
- No Sentry project exists yet: checked against a local receiver only. Account, DSN, alerts and the uptime monitor on
  `/health/ready`: P8-04, P8-11.
- PostgreSQL's duplicate-key text can still put the clashing value (an email) into our own log; it is never sent to Sentry.
- The S3 readiness check ran only against an address that does not answer (no Docker here); CI's moto job runs the good case.
- Approved rows without an ID are in P1-25-proposed-cases.md (P8-16); their tests carry API-HEALTH-001 or SEC-LOG-001 for now.

## P2-14 API conventions
- Admin Users and Activity keep numbered pages (user decision, 2026-12-25; ADR 0023). `GET /admin/users/{id}/content` still shows
  the newest 100 of each kind with totals and no pages.
- An ad's `size` and `template` stay plain strings in the schema: the service refuses unknown ones with its own message.
- The bell, the Reports page and the list of sent messages show their first page only, as before; a "load more" is P4 work.
- Test changes approved by the user (2026-12-25), shape only; the files are listed in the pull request.
- Approved rows without an ID are in P1-25-proposed-cases.md (P8-16); their tests carry API-AD-009, SEC-ERR-001 or LINT-API-014 for now.
- API-FUZZ-001 sent no CSRF token since #165, so its writes all stopped at 403 and tested nothing behind it. It sends the token
  now and passes; earlier "0 failures" results cover the GET routes only.
- The links of API-FUZZ-002 cover brands and products. Ads are left out: a new ad needs a photo, which generated data has not.

## P2 exit gate review (2026-12-25, commit 5485d57): not passed then; the failing points were fixed in P2-15
| Criterion | Result | Evidence |
|---|---|---|
| Every router function <= 15 lines | fails | 3 of 76 routes, counted from `def` to the last line with docstring: `report_issue` 22, `delete_my_account` 20, `restore_from_backup` 17 |
| import-linter clean, no P2 ignores | passes | both contracts kept, no `ignore_imports` |
| All tests green on Postgres | passes | full local run on PostgreSQL 18; CI `verify (postgres)` |
| No network call inside an open transaction | fails | 4 routes, below |
| OpenAPI snapshot updated | passes | `app.cli openapi` gives the same bytes as tests/contract/openapi.json |
| Every check green on the deploy branch after the last merge | open | PR #203 is not merged yet |

- How the transaction rule was measured: the real app on PostgreSQL with fake mail, DNS and AI, asking `pg_stat_activity` at every
  outbound call whether another connection had a transaction open; 29 routes, once inline and once with the job worker. Storage
  counts as network, because production is planned on S3-compatible storage.
- Transaction open during storage calls: `GET /users/me/export` (reads every picture), `POST /users/me/import` (each picture),
  `POST /users/me/delete` (a query before each delete opens a new one), `POST /users/me/avatar` (the sign-in read is still open).
  Mail, DNS, AI and all brand, product, ad and admin routes are clean.
- Not in the gate's text, found on the way: pyproject.toml still has five Ruff exceptions whose TODO names a finished P2 task.
  products.py `PLR0913`/`PLR0917` (P2-06) is no longer needed. Still hit: `TRY003` (P2-03, 184 places), domain/ads.py `PLR0913`
  (P2-05, one function), domain/images.py `N818` (P2-03, `ImageRejected`), storage `PLC0415` (P2-01, 5 imports).
- All of this was fixed in P2-15 (next section).

## P2-15 Exit gate fixes
- Measured again after the fix with the same probe: 42 kinds of outside call on 29 routes, none inside a transaction, inline and
  with the job worker. backend/tests/integration/test_outbound_calls.py keeps it so; admin routes and the job worker are covered by
  the probe only, not by that test.
- Still open from the gate: every check green on the deploy branch, once the user has merged PR #203.
- User decisions (2026-12-25): the Ruff exceptions `TRY003`, `N818` (ImageRejected) and `PLR0913` (build_scene) stay for good;
  UT-EMAIL-011 uses p > 0.0001 (p > 0.01 failed a fair generator once in 100 runs). The other two exceptions are gone.
- The activity lines of backup, restore and account deletion are now written after the commit (ADR 0018), like all others.
- As before: if storage fails while a deleted account's pictures are removed, the account is gone, the person sees an error and
  the remaining files stay as orphans. The file clean-up of P3 (IT-STOR-002) collects them.
- Approved rows without an ID are in P1-25-proposed-cases.md (P8-16); their tests carry REG-032..034, IT-UOW-002 or LINT-PY-004 for now.

## P3-01 Conventions
- The access line has `user_public_id` beside the numeric `user_id`; the SEC-LOG-001 test expects the number. Dropping it needs the
  user's approval.
- Done in P3-04: `archived_at` is on brands and products; the old `is_archived` columns are no longer written (ADR 0027).
- API paths and answers still use numeric ids. No P3 task names the switch to public ids (STANDARDS section 5).
- Revision 0018 stops on stored JSON that holds `\u0000`: look for it in the P8-05 rehearsal.
- Row-level security is set by migrations only, so a database made by `create_all` has none (as before).
- Approved rows without an ID are in P1-25-proposed-cases.md (P8-16); their tests carry IT-DB-003 or LINT-DB-013 for now.

## P3-02 Identity split
- Four edits of existing tests, approved by the user (2026-12-25): where they find a code's times and `consumed_at`, and a name helper
  that skips tables of later revisions. No expected result changed.
- `one_time_codes.token_hash` stays for good: links are stored tokens, not signed ones (ADR 0034).
- The privacy page does not mention the user agent and address digest of a session yet; the wording is the owner's.
- SEC-AUTHN-004 (common passwords) and PM-AUTH-004 (verify an email in Postman) are done in P3-18.
- Approved rows without an ID are in P1-25-proposed-cases.md (P8-16); their tests carry existing IDs for now.

## P3-03 Workspaces
- One line added to an existing test, approved by the user (2026-12-25): the 0016-0023 test upgrades to head before it reads rows
  with the models. No expected result changed.
- Nobody can be added to a workspace yet: no task covers inviting, removing or listing members. Until then `X-Workspace` is read but
  not in the OpenAPI document, and the web app does not send it.
- Done: `files` (P3-05), `audiences` and `briefs` (P5-07) have `workspace_id` from the start.
- A queued job keeps running if its sender is removed from the workspace, or made a viewer, before it starts.
- IT-DB-002 (a dump of schema 0008 up to head) also asks for ad version 1, so it waits for P3-07.
- The role table of SEC-AUTHZ-002 (ADR 0026) is confirmed by the user (2026-12-25).
- An account deleted by the old server while the new one starts leaves its empty workspace row behind (no brands, no members).

## P3-04 Catalogue normalisation
- Two edits of existing tests, approved by the user (2026-12-25): the link to `currencies.code` is exempt from the 64-bit rule, and
  the REG-006 test lost its expected-failure mark. No expected result changed.
- User decisions (2026-12-25): the newer of two rows with one name becomes "Name (2)"; an equal original price is refused.
- Done in P5-06: a font pair (`type_pair`) and the eight brand traits, which the playbook uses too. `fonts` is still there, see P5-06.
- Brands and products are locked while they are changed; uploads, archiving and restoring change one column and are not.
- Approved rows without an ID are in P1-25-proposed-cases.md (P8-16); their tests carry existing IDs for now.

## P3-05 Files catalogue
- `storage_key` is unique within a workspace, not in the whole table as the task says (ADR 0028, user decision 2026-12-25).
- One line added to two existing tests, approved by the user (2026-12-25): the P3-02 and P3-04 migration tests upgrade to head before
  they read rows with the models. The user allows this exact line in other migration tests when a later P3 task needs it; list
  each one in the pull request. No expected result changed.
- `width`, `height` and mostly `byte_size` are empty for files from before P3-05. `python -m app.cli copy-files` (P7-01) fills them.
- Approved rows without an ID are in P1-25-proposed-cases.md (P8-16); their tests carry existing IDs for now.

## P3-06 File clean-up
- It only reports until `STORAGE_GC_DELETE=true` is set online. P8 (go-live): read the numbers first, then the user decides (docs/07-operations.md).
- With S3 an upload in the milliseconds between the age check and the delete could lose its bytes (ADR 0029).
- Approved rows without an ID are in P1-25-proposed-cases.md (P8-16); their tests carry IT-STOR-002 for now.

## P3-07 Ad versions
- A scene still names its photo, logo and background by key, so the clean-up searches the scenes for a key (`ads_naming`).
- Every automatic save adds a version and nothing is pruned (ADR 0011 allows it later).
- A backup holds the current version only.
- Existing tests edited, approved by the user (2026-12-26): set-up in test_models.py, test_ads_api.py and test_tenancy.py. No expected result changed.
- Approved rows without an ID are in P1-25-proposed-cases.md (P8-16); their tests carry existing IDs for now.

## P3-08 Verification runs
- `check_rules` has one rule per module, all blocking; P6-01 reads the registry from it and P6-03 splits the claims rule. Nothing reads `tier` or
  `blocking` yet.
- `test_version_numbers.py` sees a changed rule only through its example ads: P6-01 and P6-03 add examples for each new rule.
- P8-05: the view needs PostgreSQL 15 or newer (`security_invoker`); check the production version before the rehearsal.
- Existing tests edited, approved by the user (2026-12-26): set-up in test_ad_service_events.py, test_tenancy.py and test_db_conventions.py. No expected
  result changed.

## P3-09 Quotas
- Done in P5-08: the AI router's calls per provider are in the database.
- `AI_BACKGROUND_DAILY_LIMIT` is the only daily limit; ad words have just the limit per five minutes (ADR 0020).
- No page shows how many backgrounds are left today.
- Existing tests edited, approved by the user (2026-12-26): test_ads_api.py (no reset of the old counter; the failed try is checked in `ai_usage`),
  test_ai_background.py (two allowance tests moved to test_quotas.py), test_regressions.py (REG-005 no longer xfail). No expected result changed.

## P3-10 Events
- Nothing reads `ad_events` yet; the admin analytics still count from the audit log.
- No line is ever deleted: how long the audit log is kept is not decided (P7-09).
- Existing tests edited, approved by the user (2026-12-26), to read and write `AuditEvent`: test_api_pagination.py, test_api_rate_limits.py,
  test_rate_limits.py, test_account_data.py, test_ads_api.py, test_demo_seed.py and test_ad_service_events.py. No expected result changed.

## P3-11 Contract
- The photo bytes in `stored_files` stay: user decision (2026-12-27), now P8-18. Run on local test databases only; production is P8-05 and P8-06.
- A merge runs the whole chain up to 0053 at once. The old server answers with errors from then until the new one takes over: plan the window in P8-06.
- 0052 does not say how many earlier prices that were not above the price it drops (ADR 0027 left them behind); count them in the rehearsal (P8-05).
- A restored backup file with an ad that has no design keeps the picture, not the words.
- Existing tests edited, approved by the user (2026-12-27); the pull request lists every one. No expected result changed.

## P3-12 ERD in CI
- The view `v_ad_state`, CHECK rules and indexes are not in it.

## P3-13 Genuine email policy
- The workflow blocklist.yml has never run on GitHub: its YAML must be fixed first ("CI to settle"); then it starts once it is on the default branch, and the owner must first allow Actions to create
  pull requests (docs/07-operations.md).
- The rules apply at sign-up only. There is no email change and no OAuth sign-up (cut by the owner); either one must call `EmailPolicy` when it is built.

## P3-14 Email verification v2 and password reset
- An account that never confirmed its address (made before email was set up) can still edit, check and download what it already has; the AC
  names creating and the AI only.
- Online the Apps Script is the only working sender until the project has a domain of its own (docs/07-operations.md, Sending email).
- `FRONTEND_ORIGIN` on Render must be the address people use, or emailed links do not work: check in P8-04.
- mail.py imports httpx when it sends, because the IT-MAIL-001 tests swap the module; changing that means editing those tests.

## P7-01 Object storage
- The AC names a MinIO container. MinIO is archived and its downloads are gone, so the tests use moto (ADR 0035). moto does not check
  signatures: try a wrong and an expired link against Supabase in P8-04.
- The copy has run on test data only; a copy of production is P8-05.
- Signed links change at every view, so browsers load pictures again each time: P7-02.

## P7-04 Backups
- The drill used the S3 test server moto, not MinIO (ADR 0035), and test data. Production is P8-05; the first nightly backup restored is P8-11.
- backup.yml has never run on GitHub: its YAML must be fixed first ("CI to settle"); then it starts once it is on the default branch and BACKUP_ENABLED is true.
- Pictures in the bucket have no second copy. Decide in P8-04 whether they need one.
- A dump with the photos in it can pass the 50 MB limit of a free Supabase bucket: P8-05 and P8-06 use BACKUP_DIR.

## P3-18 Common passwords and PM-AUTH-004
- PM-AUTH-004 says 200, but the sign-up code answers 201, because it creates the account. The case checks 200 on reading the mail and on
  `GET /users/me`, which shows the address confirmed. The catalogue row is unchanged.
- People who already have a common password keep it; sign-in does not ask them to change it.
- ADMIN_BOOTSTRAP_PASSWORD is not checked against the list: a refusal there could lock the owner out.
- The 21 catalogue cases of the cut OAuth tasks moved to P8 (P8-19, P8-20) by the user, 2026-12-27; no expected result changed.

## P4-01 Web structure
- No feature has api.ts or components/ yet: the hooks need the generated client (P4-02), and each page task (P4-04 to P4-10) adds its own.
- The profile page was rewritten with P4-12.
- shared/lib/nav.ts, shared/i18n and app/navigation.ts moved unchanged in behaviour.
- After pulling, Windows needs `npm ci` in web/ (new packages). Update the two aliases in package.json when typescript-eslint supports TypeScript 7.

## P4-02 Typed client
- window.fetch is still wrapped, for CSRF and for ended sessions: uploads, imports and reports do not use the typed client, and tests check both there.
- The catalogue lists in the old pages are still copies; the render spec (P4-06) replaces them.
- The OpenAPI document still names only 422 and `default` for errors (P1-14 note), so error codes are plain strings in the types.
- openapi-typescript names only TypeScript 5; package.json overrides its peer version. Drop the override when it names 6 or 7.

## P4-03 Design system
- No page uses Dialog or Sheet yet (the sign-in pages need none). The first that does checks their focus in a real browser (E2E); jsdom cannot.
- The API may send .woff2 files as text/plain, because Python 3.12 does not know the type and the image may have no mime.types.
  Browsers load the fonts anyway; set the type with the caching headers in P7-02.

## P4-04 Sign-in pages and guards
- What is typed in the ad editor and not yet saved is lost when the session ends. Since P4-07 that is at most the last 1.5 s of changes and any save the server refused.
- The server's own sentences (wrong code, too many tries) are English on the Bangla pages too; the page translates only the codes it knows.
- There is no Google button: the OAuth routes are P8-19 and P8-20.

## P4-05 Home
- What the sample ad checks (price, claims, typos) is a small copy for show; the real checks are the server's.
- The example pictures in web/public/img keep their hashed names; P4-06 deletes the backgrounds the render spec replaces.
- Terms and Privacy are wider than the window at 1920 px (scroll width 2160) before P4-12; not measured again since.

## P4-06 Render spec and previews
- Existing tests edited, approved by the user (2026-12-27); no expected result changed: one route added to the limited list in test_api_rate_limits.py, a body
  for the new route in test_tenancy.py, and the render spec as set-up in Create.test.tsx, create/editor.test.ts and create/model.test.ts.
- Each pause while editing draws twice, for the preview and for saving; since P4-07 it saves 1.5 s after the last change instead of 0.9 s. Not measured on the small online server.
- The spec has one arrangement ("classic"); P5-11 adds more. The editor uses the first one.

## P4-07 Editor
- The create page has the only big style sheet of its own (features/editor/editor.css), everything inside .cr-page.
- Existing tests edited, approved by the user (2026-12-28); no expected result changed: the wait in REG-036 (editor.test.ts) is 1.6 s instead of 1.0 s, and
  the tests of the page and its model moved to features/editor with the code
  (imports, types and names such as makeSession only; editor.test.ts is session.test.ts now).
- An AI rewrite of a text starts a new undo history, as before.
- The test plan's row for UT-WEB-001 is done; the page tests are proposed as UT-WEB-023, the other reducer tests as UT-WEB-024.

## P4-08 Brands and products
- The forms do not show a brand's fonts (P5-06) or a product's specs; a change leaves both as they are.
- The server's remarks about a picture, and refusals such as rude words, are English on the Bangla pages too.
- Existing tests edited, approved by the user (2026-12-28): two addresses added in app/routes.test.ts, two pages added in tests/e2e/test_i18n.py, and the new path of
  photoPrep in its own test (moved) and in adFlow.test.tsx. No expected result of a case changed.

## P4-09 Dashboard and approval
- The old dashboard could search by words and showed counts per status; the gallery filters by status and product. Both would need the server; the user may want a row.
- What a check says about a problem is English on the Bangla pages too, because the server writes it.
- The create page keeps its own checks, Approve and Download (E2E-AD-003, E2E-AD-004); P4-12 can send people to the ad page instead.
- Every opening of an ad page adds a check run, as the create page does. Nothing prunes them.
- Sharing was tried without a share window (headless Chrome) and with a stand-in; a real phone is P8-13.
- Existing tests edited, approved by the user (2026-12-28), set-up only: the new address in app/routes.test.ts, pages/Admin in test/import-rules.test.ts, the dashboard
  page object, and how test_security.py and test_catalogue.py reach products and brands. postText.test.ts moved unchanged.

## P4-10 Admin console
- Dropped from the old console: the choice of rows per page, numbered page buttons, and sorting by email and by brands.
- The details of an activity line come from the server as they are ("business_name, phone"), in English on the Bangla pages too.
- The user list asks for one page at a time by number (ADR 0023), so a sign-up between two pages can move a row.
- Hours of the day are moved by whole hours; a time zone with a half hour is off by up to 30 minutes.
- Existing tests edited, approved by the user (2026-12-28), set-up only, no expected result of a case changed: pages/Admin{Analytics,Content,Notify,Reports}.test.tsx
  became features/admin/*.test.tsx with the same checks; app/routes.test.ts (6 addresses); test/import-rules.test.ts (pages/Profile for pages/Admin);
  shared/api/client.test.ts (typed client, the untyped api() is gone); tests/e2e/pages/admin.py; tests/e2e/test_i18n.py (5 more pages).

## P4-11 Quality sweep
- What the server writes (check results, refusals, notifications) is still English on the Bangla pages.
- Saving another language in the profile does not switch the page; the switch in the top bar does. A toast on screen keeps the language it was made in.
- The numbers of the home page's examples carry the name of the example as a tooltip, not in the number: home.test.tsx expects the bare name.
- The manifest has no service worker, so there is no offline page and some browsers show no install button (P7-10). Installing was not tried on a real phone (P8-13).
- Existing test edited, approved by the user (2026-12-28): tests/e2e/test_i18n.py now switches the language on create and profile too, where it only looked for raw keys; no expected result changed.

## P4-12 Delete legacy
- Deleted on the user's word (2026-12-28): pages/hero-new with /hero-preview, and pages/home-archive. Both are in the git history, last at commit 73f06fc.
- The user approved (2026-12-28): the address in the row of UT-WEB-004, and /next/ to / in the existing tests.
- /next/<page> leads to /<page> for bookmarks, emailed links and installed apps. It can go once nobody uses it; the user decides.
- Old browser scripts deleted: scripts/e2e_ad.py, selenium_auth.py, hero_state.js; tests/e2e covers them.
- Two rows (zap:90003, Google Fonts without an integrity hash) are gone from the accepted exceptions: the gate fails on a row that matches nothing. ZAP itself has not run since; it runs on schedule or by hand, not on this pull request.
- Kept because tests pin them, though little or nothing uses them: showNavAvatar, dashStatus, the dev port in apiBase, allPages.
- Existing tests edited beyond addresses and moves, approved by the user (2026-12-28): test/import-rules.test.ts expected the old folders to be left out of the
  import rules; it now expects that no folder is. Create.test.tsx lists the parts of the page itself instead of reading create.html; the editor's
  accessible.test.tsx sets the language directly and opens the report form, because the old header is gone.
- pages/accessible.test.tsx is split over app, home, profile and editor with the same checks.

## P5-01 Gaps of P0-P4
- The model lists of Gemini and Groq were read with real keys (2026-12-28). There are no OpenRouter or Cloudflare keys here: look for their lines
  `AI models: ... offers ...` in P8-07. Cloudflare's documents do not name the field with the model's id; the code reads `name`.
- A picture that changes by less than the golden limit, or in a part no golden shows, does not ask for a higher `RENDERER_VERSION`.

## P6-01 Rule engine (done 2027-01-01)
- Edited existing tests, set-up only: test_ad_state.py names the rule `price_matches` directly, because `rule_for` is gone; `check` in features/ads/testing/records.ts has the three new fields.
- Edited existing tests, allowed by the user (2027-01-01): two in test_migrations_verification.py add the columns of 0062 by hand before today's models read the old schema. Their ads have no saved
  design, so 0053 stops them on the way to head. No expected result changed.

## P6-02 Readability rules (done 2027-01-01)
- Our own ads that get advice: the old story arrangement (button at 90% of the height, which the platform covers) and long Bangla words in `text_led` (20 to 27% words). Contrast of price and
  button in the colours "sunrise" is 3.54: enough for bold words, not for thin ones.
- The browser test helper `checks()` in tests/e2e/pages/ad.py keeps one result per part of the ad.
- Edited existing tests, allowed by the user (2027-01-01): test_designed_ad_rules.py expects `RULESET_VERSION` 5; tests/e2e/test_ad_page.py expects the part `quality` too; API-VER-001 (catalogue and
  test_ads_api.py) the same; PM-AD-004 (catalogue and collection) 10 checks instead of 4; test_migrations_verification.py the 4 rules of the older revision it stops at.

## P6-03 Fact rules (done 2027-01-01)
- Edited existing tests, allowed by the user (2027-01-01): test_designed_ad_rules.py expects `RULESET_VERSION` 6, and may be raised again with each later P6 task that changes the rules;
  test_api_ad_versions.py names the 10 rules that apply to its ad, because rules with nothing to check give no result.
- The editor's own list of risky phrases (UNSUP in features/editor/model.ts) is shorter than the server's; the server's check finds the rest after saving.
- "Save ৳300" is not worked out from the prices: the claims rule reports 300 as a number nobody entered, also when it is right.
- Bytes of the product photo are compared with their fingerprint in P6-08; for the logo it is done here.

## P6-04 Auto-fix (done 2027-01-01)
- Edited existing tests, allowed by the user (2027-01-01): the list of limited routes in test_api_rate_limits.py has `/ads/{ad_id}/fix`; the helper in test_migrations_verification.py adds
  the column `fixed_by` of 0065 as well.
- The rate of repaired problems on the 50 briefs is under P6-10.
- The repair answers inside the request, also when an AI writes. With two slow AI services it can take long; `Prefer: respond-async` as for the other AI routes is not built (P6-07 shows a busy button); look at it when P8-04 measures real AI services.
- Added on 2027-01-02 ("Fix everything", the user): Fix takes the product's new photo, and draws a missing or wrong picture again (ADR 0059). Existing tests changed for it, name them in the PR: the rules without Fix in
  test_repair.py (`photo_unchanged` and `product_pixels` left the list), and "a problem nobody can repair" in test_api_repair.py, which now uses an offer that is over instead of a new photo.
- A damaged or missing photo shows a Fix button that answers "could not be fixed", like a damaged logo: `fixable` is known per rule, not per problem.
- A picture of an older renderer that differs (`picture_old`) has no Fix; saving the ad again helps.
- New places keep off other words but not the order of the pieces: in the old story arrangement the button goes above the price.

## P6-05 Reading the words back (done 2027-01-01)
- The address is `/ads/{id}/versions/{version_no}/findings`, not `/ad-versions/{id}/findings` as in the plan (ADR 0060).
- `RULESET_VERSION` 7; test_designed_ad_rules.py expects it, as the user allowed for P6 on 2027-01-01.
- Edited existing test, allowed by the user (2027-01-01): the list of bodies in test_tenancy.py has `add_ad_findings`.
- The button is only on the ad's page; P6-07 left it there, because the editor has unsaved edits.
- Words printed over other words are often still read (5 of 16 noticed). P6-12 (AI opinion) can look for them.
- Tried in Chrome on the development computer only, also in phone size. A real phone with 2 GB, Safari and Firefox: P8-13.

## P6-07 Scorecard (done 2027-01-01)
- The address of the plan, `/ad-versions/{id}/fixes/{rule}`, became `/ads/{id}/fix` with a list of rules in P6-04 (ADR 0061).
- No existing test was changed. New: a test of the editor's colours in adFlow.test.tsx, two in test_api_repair.py.

## P6-08 Product integrity (done 2027-01-01)
- The plan's "pixel hash" became a comparison of small squares (ADR 0062): a hash changes with every scaling.
- Words that hide more than nine tenths of the product now stop the approval ("cannot verify"); `text_off_product` alone was advice. It happens only when the seller moves or zooms the product under the words.
- P7-02 (WebP pictures) has to keep this check passing: measure the largest difference again, the limit is 24 and PNG reaches 18.
- Existing tests changed with the user's yes (name them in the PR): test_repair.py (rules without Fix), test_api_ad_versions.py (checks of a clean ad), PM-AD-004 (collection and catalogue) 11 checks instead of 10.
- E2E-AD-005 and E2E-AD-009 each failed once in a full run ("Skip" of the guide was pressed and nothing happened). Cause: while a page change is animated, Chrome gives every tap to the root element, also on the first page.
  Fixed in web/src/app/taps.ts; tests/e2e/test_page_change.py holds the animation still and fails without it. A CSS rule (`pointer-events: none` on `::view-transition`) does not help.
- The project drive was slow on 2027-01-01 (93 ms for each write to disk), so a local test stack could take over 60 seconds to start.

## P6-09 The server's words in Bangla (done 2027-01-02)
- Existing test changed with the user's yes (name it in the PR): test_api_error_envelope.py (SEC-ERR-001) and the sentence in docs/testing/api.md also allow `words` in an error.
- A person who reads Bangla daily should look over `web/src/shared/i18n/locales/server.bn.ts` once (about 330 short texts, written by the agent): put it to P8-15.
- Still English on purpose: what an admin writes, the activity log, emails, notes in `GeneratedCopyRead.warnings` (no page shows them), and check results and notifications from before.
- A sentence about wrong contact details in a check is a little more general on the page than in the API: one code stands for a link, an email address and a phone number.
- The first JavaScript file is now 224 KB compressed; the budget of P7-10 is 250 KB. Loading each language on its own would save most of it.
- New rules for sentences: `say(...)` with a code; `make messages`; a text in both `server.*.ts` files. mypy, test_sentences.py and serverWords.test.ts catch each step that is left out.

## P6-12 Vision critic (done 2027-01-02)
- One real look on 2027-01-02, at a picture of P6-10 with another product's brief: Cloudflare did not answer, Gemini did in 3.2 s in all. Usable scores and natural Bangla notes; it noticed that the product is an unclear brown block. One
  picture is no proof: P8-15, point 1.
- The button shows only where a service of `AI_VISION_CHAIN` has a key. The browser tests run without an AI, so only the unit, API and web tests cover it.
- Nobody checks the notes for truth; the page calls them an AI's opinion. The editor shows an opinion that is there, but has no button, like the reading of the words (P6-05).
- The notes that the evaluation of P6-10 could use (scores beside those of people) are not built; it would cost 150 free calls.
- Edited existing tests, as the user allowed for P5 to P8 (2026-12-30) and for the rules of P6 (2027-01-01): the new address in test_api_rate_limits.py (API-RATE-001), `RULESET_VERSION` 9 in test_designed_ad_rules.py, and the new field in
  features/ads/testing/records.ts. With the user's yes (2027-01-02): test_repair.py (rules without Fix) names `ai_opinion`. Name them in the PR.
- Found and repaired: since P6-09 the image could not be built, because `npm run build` type-checks a test that reads tests/contract/messages.json, and the Dockerfile did not copy that file. The web stage was built in
  a clean folder (2027-01-02); CI builds the whole image after the push.
- Found, not changed: Docker on this computer has no buildx. The old builder does not read backend/Dockerfile.dockerignore and copies the Windows `web/node_modules` into the image, so an image build in the working folder
  fails with TypeScript errors. Installing buildx (`docker-buildx` on Arch) solves it; until then verify-e2e uses throw-away local APIs.

## P6-11 Clean shapes (done 2027-01-02)
- Built without a Cloudflare key. On 2027-01-02 the user added one (P6-06) and two library paintings were made for real (3 to 4 s each): a plastered wall with light, and a white wall with the shadow
  of a window. No objects, people, flags or writing; Gemini said the same. The green wall of Eid has long cracks, which is no object but not pretty.
- Found, not changed: the library asks for "Soft daylight" and "Deep and dark all over" in one prompt for a dark theme. The Eid painting came out bright, so the library would not keep it
  (`is_as_asked`). One picture is no proof; if the first nights keep few dark ones, give dark themes settings without daylight. Owner: P8-15, point 1.
- Existing tests changed with the user's yes (2027-01-02; name them in the PR): an AI that leaves one of the four questions about a painting out has given no answer (test_backdrops.py,
  test_backgrounds.py; test_library_fill.py takes its answers from there), and the prompt of the create page no longer names the product (test_ai_background.py, and one line of test_ads_api.py). `shows_text` is now `shows_unwanted`.
- Paintings of the create page are still not looked at (see P5-13).
- The four ready pictures of the app stay: the team supplied them and their flowers and leaves are tidy.
- The seller cannot switch the shapes of an ad off or move them.
- In the wide sizes there is little room, so shapes are small there, and a full arrangement gets hardly any.

## P6-10 Evaluation, second part (done 2027-01-02)
- The exit gate of P6 (80% of the blocking problems repaired) is met: 91.6% over all kinds of errors. It was 75% until the user asked to fix it (2027-01-02); see "P6-04 Auto-fix". An offer that is over still has no repair.
- All products of the set have the same drawn photo, a brown box. Before people rate (P8-15) the pictures need real product photos, or the raters must be told; the user has to supply photos with a clear licence.
- The ads come from the plans of 2026-12-31, so no AI quota was used. Made again after P6-11 (2027-01-02, reports/evaluation/checked/rating); to repeat: `make evaluate ARGS="--plans reports/evaluation/plan/results.json --jobs 4 --raters 8"`.
  That file is not in git; without it, `ARGS="--real --ask plan --raters 8"` makes new plans.
- The questions on the sheet are bilingual and written by the agent; a person who reads Bangla daily should look at them (P8-15).
- No existing test was changed; 11 test functions were added to test_evaluate.py. The full run in the gate takes about a minute longer.

## P5-18 Small photos
- Photos under 320 px that are stored already stay as they are, and ads can still be made with them; only a new upload is refused.
- Restoring an account does not look at the size of its photos, so an old small photo comes back.
- An existing test was changed as approved with the case: test_small_product_image_is_accepted_with_a_warning sends 400 px instead of 300 px.

## P5-19 No inline styles in the page policy
- ZAP has not run with the new policy: no Docker here, and pushes are held. After the push of P5, put the label `security` on PR #203 and see the `zap` job green; its two
  exceptions (`zap:10055`) are gone, so it fails when the policy still allows inline styles.
- Every browser test now ends with a look at the browser's log and fails when the policy refused something. Only Chrome was tried; Safari and Firefox: P8-13.
- The page for the emailed code (/verify-email) was opened with a changed answer of the server, because a new account can no longer be unconfirmed.
- The page object of the editor waits until a piece stands still before it drags it: the page was still scrolling after typing, and about half of such drags missed the piece.
- Found, not changed: on a phone the first tap on a piece of the ad scrolls the page down to its tools (more than 1,000 px), so a quick second tap, which should start typing, misses it.
  Once the piece is selected, two taps work. The user decides whether the page should stay where it is.
- Found, not changed: test_library_fill.py::test_a_painting_for_a_plan_is_counted_for_the_site (P5-14) expects that the whole test database has no audit event. It failed in `make verify-fast` (also on 2027-01-02, P6-12, the only failure of that run),
  where 146 events of other tests were there, and passed on the rerun; `make verify` and the PostgreSQL run pass. It should compare the count before and after. Changing an existing test needs the user's yes.
- Chrome closed by itself once during E2E-AD-009 (`invalid session id`); the rerun, eight repeats and the next full run passed. Cause not found.
