# TASKS ledger

Status: todo | wip | done | blocked | skip. Edit only the St cell (and add rows at the end of a phase).
Deps: task IDs that must be `done` first; `Px` = the whole phase. Verify: the check that proves AC.
Details and acceptance criteria: docs/agent/phases/P<n>.md, section with the same ID.
Local first (ADR 0013): P0-P7 are built and verified on the local stack; nothing goes live until P8. Update 2026-12-20: pull
requests to the deploy branch (`step-01-repo-setup`; Render deploys it when CI passes) are normal now; do not push to it directly. "In CI" in a Verify cell means the same command
passes locally now and on GitHub in P8-02.
Done also needs every CI check on the task's pull request to succeed on GitHub (added 2026-12-24; see the CI gate in each
phase file).
Work branch (2026-12-24, CLAUDE.md HARD RULE): after every meaningful change the agent commits and pushes to `agent/work`;
its one draft PR to `step-01-repo-setup` must show every CI check green before the next change or a `done` status. The user merges.
Temporary (2026-12-30, the user's decision): tasks are committed locally and pushed once per phase (P5 to P8), when the user says so. In P5-P7 CI is
not awaited and does not hold up `done`; what fails is listed in LEFTOVERS.md, "CI to settle", and all of it is settled before P8 starts or
PR #203 is merged. The local checks of each task stay as they are.

Order (2026-12-28, the user's rule): from P5 on, the numbers are the order of the work, and a task depends only on lower numbers. A new task goes to the end
of its phase; one that others need goes to its place, and the open ones behind it move up. `backend/tests/unit/test_task_ledger.py` holds this. Old and
new numbers: end of P5.md.

| ID | St | Deps | Title | Verify |
|---|---|---|---|---|
| P0-01 | done | - | Default Groq model to openai/gpt-oss-120b; confirm Gemini id | unit test of provider order; live call |
| P0-02 | done | P0-01 | AI smoke script against the local app with real keys (live run: P8-07) | copy_source != basic on local |
| P0-03 | done | - | Server approval endpoint + gated download (minimal) | API tests: approve, edit resets, 409 on export |
| P0-04 | done | P0-03 | Show verification result and Approve in create page | e2e: verify -> approve -> download |
| P0-05 | done | - | Hide background removal behind a flag | button absent when flag off |
| P0-06 | done | - | Large-photo memory check in a local 512 MB container (live: P8-08) | no 5xx; peak memory < 450 MB |
| P0-08 | done | P0-03 | Postman collection v1 (PM-*-P0*) + Newman HTML report | newman green locally and live smoke |
| P0-09 | done | P0-04 | Selenium smoke suite (E2E-*-P0*) with step screenshots | suite green on local stack |
| P0-10 | done | P0-08,P0-09 | `make demo-tests` + test evidence bundle (pytest HTML, coverage, Newman, Selenium shots) | bundle opens offline |
| P0-07 | skip | P0-01..06,P0-10 | Demo rehearsal on the local stack (live rehearsal: P8-13) | local checklist ticked |
| P1-01 | done | P0 | PR template; CODEOWNERS; commitlint (local hook + CI job file); branch rename/protection: P8-02 | commitlint rejects a bad message locally |
| P1-02 | done | P1-01 | ruff format + expanded rule sets; fix or task-tagged ignores | ruff check/format clean |
| P1-03 | done | P1-02 | mypy --strict blocking on backend/app | mypy exit 0 in CI |
| P1-04 | done | P1-02 | import-linter contracts for target layers | lint-imports in CI |
| P1-05 | done | P1-02 | Coverage gates: backend 85% (domain 95%), web 80% | CI fails below |
| P1-06 | done | P1-01 | Renovate config, dependency pinning policy (Renovate live and key revocation: P8-03) | config validates locally |
| P1-07 | done | - | Consolidate docs to ~12 files + adr/; archive rest | docs/README index valid, no dead links |
| P1-08 | done | P1-02 | Docstring rules (Ruff D, google) + TODO(task) checker | CI fails on bare TODO |
| P1-09 | done | P1-02..08,P1-12 | pre-commit mirrors verify-fast; CI jobs call the same make targets | CI uses make targets only |
| P1-10 | done | - | ADRs 0009 layers, 0010 tenancy, 0011 ad versions, 0012 jobs | ADRs merged |
| P1-11 | done | P1-02 | Adopt test catalogue (docs/testing), `tc` marker, traceability checker + matrix report | traceability.py green |
| P1-12 | done | P1-11 | verify runner (`scripts/verify.py`): fast/full/e2e/security stages, testmon, reports/summary.md | make verify* targets work |
| P1-13 | done | P1-11 | Test infrastructure: polyfactory factories, Postgres rollback fixture, time-machine, fakes (AI, mail, DNS, OAuth IdP) | fixtures used by 3 suites |
| P1-14 | done | P1-13 | API suite framework + Schemathesis fuzzing (API-FUZZ-001) + OpenAPI response validation | API cases due in P1 pass |
| P1-15 | done | P1-13 | Selenium framework: page objects, data-testid, headless + mobile, screenshots, axe; compose.test.yml stack | E2E cases due in P1 pass |
| P1-16 | done | P1-14 | Postman framework: collection, environments, schemas, Newman junit+htmlextra in CI; live smoke: P8-09 | PM cases due in P1 pass |
| P1-17 | done | P1-06 | Security pipeline: Semgrep, pip-audit, osv-scanner, npm audit, gitleaks, Trivy, Hadolint, ZAP baseline+API | SEC-SCAN gates green |
| P1-18 | done | P1-14..17 | Evidence site built locally: Allure (all suites), coverage, traceability, Newman, security reports; Pages: P8-10 | reports/site opens offline |
| P1-19 | done | P1-12 | Regression proofing: REG workflow, golden-image tests, weekly mutmut on domain (>= 80%), flake policy | REG-001..007 tests exist |
| P1-20 | done | P1-03,P1-08 | Type hints and docstrings for scripts/ (drop scripts from the ANN and D1 ignores) | ruff clean without those ignores |
| P1-21 | done | P1-02 | Split long functions flagged by PLR0912/0913/0915/0917 and PLW0603 in app/ and scripts/ (rows tagged P1-21) | P1-21 ignores removed |
| P1-22 | done | - | httpx missing from backend/requirements.txt: AI copy, AI backgrounds, photo check and mail cannot run in the Docker image | REG case; request from the built image |
| P1-23 | done | - | scripts/e2e_auth.py targets the old pages; with web/dist built they redirect to React (no #logout). Port it or retire it for tests/e2e | script passes or is removed |
| P1-24 | done | P1-07 | After the 17 Dec faculty review: move 20-test-on-your-pc, 21-faculty-demo, 23-team-roles, 31-testing, 35-demo-accounts to docs/archive/; merge 31 into 08-testing and 23 into 09-contributing; update the map in docs/README.md | make docs-links green; only the 12 docs + adr/ archive/ agent/ testing/ in docs/ |
| P1-25 | skip | P1-11 | Tag legacy tests with case IDs: map each test in tests/traceability-baseline.txt to a catalogue case (team adds missing cases) or delete it as a duplicate; empty the baseline | traceability.py green with an empty baseline |
| P1-26 | done | P1-19 | Raise the domain mutation score to 80% (65.6% on 2026-12-18: 825 survivors, most in profile_checks, generation, ads, images, normalize, grounding; reports/mutation/survivors.txt) | make mutation green |
| P1-27 | done | P1-15 | compose.test.yml e2e: Newman (:8000) and Selenium (:8001) share one database, so Newman's unverified e2e-admin makes E2E-ADMIN-001/E2E-I18N-001 fail on the mail stack (no code email; found in P1-09). REG row + fix (separate databases or a resend in ensure_account) | make verify-e2e green on compose |
| P1-28 | done | P1-11 | Tests for the 19 due P1 cases no legacy test covers (found in P1-25): LINT-DEP-017, LINT-DOC-016, LINT-PY-005, LINT-WEB-008/009/010, SEC-AUTHN-001, SEC-AUTHZ-005, SEC-DEP-001, SEC-INJ-001/002/004, SEC-SESS-001/002/003, SEC-SSRF-001, SEC-UPL-002/003/004 | traceability.py --phase P1 has no "due but no test" problem |
| P1-29 | skip | - | UT-IMG-006: a product photo under 600 px is accepted with a low_resolution warning; the case says rejected (logos already are, REG-013). Needs the user decision first (it changes what sellers can upload and two legacy tests) | UT-IMG-006 product half passes, or the case is changed by the team |
| P1-30 | done | - | Pillow deprecation: rendering/render.py uses Image.getdata (removed in Pillow 14, 2027-10); switch to get_flattened_data | no DeprecationWarning in the render tests |
| P1-31 | skip | P1-28 | Restore backend/tests/goldens/render/ and drop the false 2026-12-19 "x" row in APPROVALS.md (written by the REG-026 test bug from stale Dec 17 candidates): run the golden test, review reports/goldens/review.html, `make goldens-approve REASON="restore after REG-026"`. Needs a person (approval is human) | UT-RND-004 golden test green |
| P2-01 | done | P1 | App factory wiring; remove module-level engine/storage/settings singletons | tests override deps |
| P2-02 | done | P2-01 | Nested settings groups; catalogue enums (size, template, role, language) | mypy, unit tests |
| P2-03 | done | P2-01 | Unit of work, repository base, domain error hierarchy + central mapping | error contract tests |
| P2-04 | done | P2-03 | Repositories (user, brand, product, ad) with scoped queries, eager loads | query-count tests (no N+1) |
| P2-05 | done | P2-04 | AdService: create, edit, rewrite, background, verify, approve | routers <= 15 lines; tests |
| P2-06 | done | P2-04 | CatalogueService for brands/products | tests; routers thin |
| P2-07 | done | P2-04 | AuthService, AdminService; admin stats read model | admin tests green |
| P2-08 | done | P2-05 | Postgres jobs queue + worker; AI copy/background as jobs; polling API | job tests; request returns <300 ms |
| P2-09 | done | P2-03 | Postgres rate limiter on auth and AI routes | 429 tests |
| P2-10 | done | P2-05 | Rendering hardening: typed errors, warnings, no silent except | render tests; no bare except |
| P2-11 | done | P2-03 | AI router: task chains, health, quotas, model ids in settings, adapters | router unit tests with fakes |
| P2-12 | done | P2-01 | Security headers + CSRF double-submit token | header and CSRF tests |
| P2-13 | done | P2-01 | Readiness probe, optional Sentry, request metrics in logs | /health/ready test |
| P2-14 | done | P2-03 | API conventions: error envelope, cursor pagination, operationIds | OpenAPI snapshot test |
| P2-15 | done | P2-07,P2-14 | Exit gate fixes: account, reports and notifications behind services; no storage call in an open transaction; finished-task Ruff exceptions | routes <= 15 lines; transaction test on Postgres |
| P3-01 | done | P2 | Naming convention, base mixins (public_id UUIDv7, timestamps, archived_at), updated_at trigger | migration up/down/up |
| P3-02 | done | P3-01 | Identity split: credentials, admin_factors, one_time_codes, sessions; citext email | auth tests unchanged green |
| P3-03 | done | P3-01 | Workspaces + members; backfill; WorkspaceContext; scope all repos | cross-tenant tests 404 |
| P3-04 | done | P3-03 | Catalogue normalisation + CHECKs + partial unique indexes + currencies | race test; constraint tests |
| P3-05 | done | P3-03 | Files catalogue; product_images; logo/avatar FKs; backfill | file FK tests |
| P3-06 | done | P3-05 | File garbage-collection job | GC test leaves referenced files |
| P3-07 | done | P3-03 | Ad versions, renders, post texts, approvals; backfill v1; gate export | approval-by-version tests |
| P3-08 | done | P3-07 | Verification runs/findings, check_rules, v_ad_state view; backfill | state view tests |
| P3-09 | done | P3-03 | ai_usage table + QuotaService (replaces in-memory dict) | quota survives restart test |
| P3-10 | done | P3-03 | audit_events (from activity_events) and ad_events | admin activity tests |
| P3-11 | done | P3-02..10,P7-01,P7-04 | Contract: drop duplicated columns, booleans, old tables (stored_files bytes: P8-18) | migration + backup done |
| P3-12 | done | P3-08 | Data-model doc and ERD generated from metadata in CI | ERD diff check |
| P3-13 | done | P3-02 | Genuine email policy: syntax, MX/null-MX DNS check, disposable blocklist (CC0) + refresh job, typo hints | UT-EMAIL, API-EMAIL-001/002 |
| P3-14 | done | P3-13 | Email verification v2 (code + link), resend cooldown, attempts, password reset, Gmail sender setup (Apps Script / SMTP; Mailjet, Brevo fallback) | API-EMAIL-003..011 |
| P3-15 | skip | P3-02 | Google sign-in (OIDC code + PKCE, state, nonce, JWKS validation) + oauth_accounts | UT-OAUTH, API-OAUTH |
| P3-16 | skip | P3-15 | Account linking settings: link/unlink, safe link rules, last-method protection | API-OAUTH-006..008, SEC-OAUTH |
| P3-17 | skip | P3-16 | Facebook Login (optional, flag off by default) | same cases with provider facebook |
| P3-18 | done | P3-02 | Refuse the 10,000 most common passwords (local list); Postman case for a verified email; the user decides what happens to the catalogue cases of the cut OAuth tasks | SEC-AUTHN-004, PM-AUTH-004 |
| P4-01 | done | P2-14 | Frontend architecture: app/features/shared, ESLint boundaries, Prettier | lint boundaries |
| P4-02 | done | P4-01 | Generated OpenAPI client + Query hooks + error handling | contract test in CI |
| P4-03 | done | P4-01 | Design system tokens and base components; Bangla fonts; dark mode | component tests, axe |
| P4-04 | done | P4-02 | Auth pages and route guards; remove AdBanaoAuth global | e2e auth |
| P4-05 | done | P4-03 | Home page in React; delete home.ts/home.html | visual check |
| P4-06 | done | P4-02 | Render spec API + server previews; delete duplicated constants/assets | preview == download test |
| P4-07 | done | P4-06 | Editor rewrite: state machine, undo/redo, keyboard a11y, versions | editor tests |
| P4-08 | done | P4-03 | Brands and products pages (RHF + Zod) | form tests |
| P4-09 | done | P4-07 | Dashboard, gallery, scorecard and approve flow | e2e approve |
| P4-10 | done | P4-03 | Admin console rewrite | e2e admin |
| P4-11 | done | P4-04..10 | i18n completeness, axe audit, PWA manifest | locale test; axe 0 serious |
| P4-12 | done | P4-04..11 | Delete web/src/legacy, frontend/, redirects; SPA at / | no legacy refs (rg) |
| P4-13 | done | P4-03 | Notifications: bell for every user, admin sends to one user or all (merged #183, #190, #192) | API-NOTIF-001..004, UT-WEB-045 |
| P4-14 | done | P4-03 | Report a problem from the ad maker; admin Reports page (merged #185) | API-REPORT-001..003, UT-WEB-046 |
| P5-01 | done | - | Close the small gaps the audit of P0-P4 found (list in P5.md) | each gap has a test or is gone |
| P5-02 | done | - | AI text may repeat phone numbers and links that are in the entered facts | proposed UT case passes |
| P5-03 | done | - | Bangla rendering: fribidi, Raqm check, OFL Bengali fonts, taka glyph | golden images |
| P5-04 | done | P5-03 | Playbook v1 JSON + schema + loader + tests | schema validation in CI |
| P5-05 | done | P5-04 | Palette engine with WCAG contrast enforcement | unit tests |
| P5-06 | done | P3-04,P4-08,P5-02,P5-04 | Brand profile: vision, traits, palette, fonts, word rules, contact | API + UI tests |
| P5-07 | done | P5-04,P5-06 | Audiences and briefs; free-text extraction; inferred chips | brief tests |
| P5-08 | done | P3-09 | AI router: calls per provider and day in the database | budget survives restart test |
| P5-09 | done | P5-07 | Evaluation harness, first part: 50 briefs and the script that measures validity and latency | harness runs with fakes in the gate |
| P5-10 | done | P2-11,P5-02,P5-05,P5-07,P5-09 | Planner: one structured call -> DesignSpec; repair; rules fallback | 50-brief harness valid >= 95% |
| P5-11 | done | P4-06,P5-03,P5-04,P5-05 | Layout archetypes (8 per size), auto-fit, scrim, shadow, feather | golden images |
| P5-12 | done | P5-03,P5-10 | Post text per platform from spec; one price formatter | tests |
| P5-13 | done | P2-08,P5-05,P5-10,P5-11 | Background service: library-first, FLUX job, procedural fallback | service tests |
| P5-14 | done | P5-08,P5-13 | Nightly background-library fill job with tags | job test |
| P5-15 | done | P3-07,P5-10,P5-11,P5-12,P5-13 | Three variants with rationale; pick -> version | e2e generate |
| P5-16 | done | P4-07 | In-browser cutout with u2netp (Apache-2.0) | cutout test; memory ok |
| P5-17 | done | - | Keep a hidden added text after a reload (approved by the user, 2026-12-29) | hide a text, save, reload, show it: the words are there |
| P5-18 | done | - | Product photos: refuse under 320 px, warn below 600 px, and say what to do, in English and Bangla (UT-IMG-006, approved 2026-12-29) | UT-IMG-006 as approved |
| P5-19 | done | - | Page policy without inline styles (approved by the user, 2026-12-29) | no `'unsafe-inline'`; no page breaks; the two `zap:10055` rows are gone |
| P6-01 | todo | P3-08 | Rule engine: pluggable checks, catalogue, severities, blocking | engine tests |
| P6-02 | todo | P5-05,P5-11,P6-01 | Readability checks: contrast, size, busy bg, overlap, safe zones, density | rule tests |
| P6-03 | todo | P5-07,P5-12,P6-01 | Fact checks: offer maths, claims vs product_claims, price consistency | rule tests |
| P6-04 | todo | P5-10,P6-02,P6-03 | Auto-fix engine (max 2 rounds) | fix tests |
| P6-05 | todo | P4-07,P5-03,P6-01 | Tier 2 OCR read-back in browser (tesseract.js, ben) | OCR test fixtures |
| P6-06 | todo | - | **The user adds API keys** (local): ask for Cloudflare, offer OpenRouter; say where each comes from and goes. Ask when P6 starts | `/health/providers` lists them; one real call each |
| P6-07 | todo | P4-09,P6-04 | Scorecard UI, Fix buttons, approve gate | e2e |
| P6-08 | todo | P5-11,P6-01 | Product region pixel-hash integrity check | rule test |
| P6-09 | todo | P6-01 | Everything the server says (findings, refusals, notifications) in Bangla too | API codes all have an en and bn text |
| P6-10 | todo | P5-09,P5-15,P6-07 | Evaluation, second part: blocking and auto-fix rates on the 50 briefs; rating sheet (the rating by people: P8-15) | report in docs |
| P6-11 | todo | P5-11,P5-13,P5-14,P6-06 | Clean shapes: objects of a background are drawn by code, the AI paints only light, texture and blur; malformed objects are refused. Before P6-12 | shape goldens; prompt and refusal tests |
| P6-12 | todo | P2-11,P5-07,P6-01,P6-11 | Tier 3 vision critic, advisory | router fake tests |
| P7-01 | done | P3-05 | S3 storage (MinIO locally, Supabase Storage S3 API at go-live, ADR 0014); blob copy script; presigned GET | storage tests on local MinIO |
| P7-02 | todo | P6-08,P7-01 | Shrink on upload, WebP renders, cache headers and ETags | image tests |
| P7-03 | done | P4-12 | Static asset caching and compression; optional static host | caching and compression tests (Lighthouse: P7-10) |
| P7-04 | done | P7-01 | Backup and restore scripts; timed restore drill on local Postgres (nightly Action: P8-11) | drill log |
| P7-05 | todo | P2-13 | Provider failure alerts, daily admin summary; Sentry/uptime wiring behind settings (accounts: P8-11) | alert test |
| P7-06 | todo | P5,P6,P7-02 | Load test in a local 512 MB container (Locust/k6); fix hotspots | p95 and memory report |
| P7-07 | todo | P4-12,P6-07 | Selenium suite complete to catalogue (all E2E cases of P0-P7), desktop + mobile; post-deploy smoke: P8-09 | 100% of those cases pass |
| P7-08 | todo | P7-07 | Postman collection complete to catalogue (all PM cases of P0-P7); live read-only run: P8-09 | 100% of those cases pass |
| P7-09 | todo | P3-03,P5-15 | Workspace export and erasure (privacy and terms pages, own backup and self-delete exist) | erasure test |
| P7-10 | todo | P7-02 | Web performance budgets and PWA | budget check in CI |
| P7-11 | todo | P7-02,P7-05..09,P7-10 | Security review: ASVS L2 auth/session/access, ZAP full scan on the local stack, manual pentest checklist; fix all | 0 known high/critical |
| P7-12 | todo | P7-11 | Release candidate: changelog, docs, demo script, go-live checklist (tag: P8-17) | RC checklist complete locally |
| P8-01 | todo | P7 | Go-live readiness: full verify, e2e and security green locally; production settings and data plan written | readiness checklist ticked |
| P8-02 | todo | P8-01 | Push; CI green on GitHub; rename default branch to main (render.yaml, CI triggers); branch protection; SARIF upload | PR blocked without checks |
| P8-03 | todo | P8-02 | Renovate on GitHub; **the user makes new API keys**: revoke or rotate every key used during development | Renovate PR opens; keys rotated |
| P8-04 | todo | P8-03 | Production settings: **the user adds the new API keys on Render**; Render env, Supabase Storage bucket, Gmail mail sender, Sentry DSN | production settings check passes |
| P8-05 | todo | P8-04 | Production data rehearsal: backup + restore drill; whole migration chain and blob copy on a restored copy of production (local Postgres or a second free Supabase project) | branch migrated; timings recorded |
| P8-06 | todo | P8-05 | Go-live deploy: merge to the deploy branch, run migrations and blob copy, rollback plan ready | /health/ready green; rollback written |
| P8-07 | todo | P8-06 | Live AI smoke (was P0-02's live run) | copy_source != basic on live |
| P8-08 | todo | P8-06 | Live 16 MP photo check and Render memory graph (was P0-06's live run) | no 502; memory < 450 MB |
| P8-09 | todo | P8-06 | Post-deploy smoke after every deploy: Newman live Smoke folder + E2E-SMOKE-001 | smoke green after deploy |
| P8-10 | todo | P8-06 | Evidence site published to GitHub Pages; README links it | site live |
| P8-11 | todo | P8-06 | Uptime monitor, Sentry alerts, nightly pg_dump Action; restore drill on production backup | first nightly backup restored |
| P8-12 | todo | P8-06 | Live security: ZAP baseline (passive) on live, headers and TLS check | 0 known high/critical |
| P8-13 | todo | P8-07..12 | Live sweep: every done task works on the deployed app; live demo rehearsal checklist | checklist ticked |
| P8-14 | todo | P8-06 | Every check green on the deploy branch after the go-live merge: closes that last point of the exit gates of P2 to P7 | gh run list on the deploy branch |
| P8-15 | todo | - | Decisions and approvals only people can give (list in P8.md); any time, the earlier the better | every point answered |
| P8-16 | todo | P8-15 | Tag the tests that wait for approved rows and empty the baseline (was P1-25) | traceability.py green with an empty baseline |
| P8-17 | todo | P8-13,P8-14,P8-16 | Release v1.0.0: tag pushed, changelog final | tag pushed |
| P8-18 | todo | P8-06,P8-11 | Remove the photo bytes from the database (split from P3-11 by the user, 2026-12-27) | second copy finds nothing left; app shows every picture |
| P8-19 | todo | P8-17 | Google sign-in, moved from P3-15 by the user (2026-12-27); after the release | UT-OAUTH-001..005, API-OAUTH-001..005/009, SEC-OAUTH-001/002, IT-OAUTH-001, E2E-AUTH-005 |
| P8-20 | todo | P8-19 | Account linking, moved from P3-16 by the user (2026-12-27); Facebook (P3-17) stays cut | UT-OAUTH-006/007, API-OAUTH-006..008, SEC-OAUTH-003 |
