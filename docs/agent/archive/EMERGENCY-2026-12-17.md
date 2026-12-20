# EMERGENCY — deviation from the phase plan (opened 2026-12-17)

**CLOSED 2026-12-18 by the project owner.** No longer a work order. Every open item (sections 3, 4, 6, 8) was moved to the
"Carried over from the closed EMERGENCY" section of docs/agent/phases/P2.md..P8.md; the tasks named there own it. Kept for history.

This file records an approved, temporary deviation from docs/agent/TASKS.md and how it is run. While it is open,
it takes precedence over the order in TASKS.md, but not over the HARD RULE or the invariants in CLAUDE.md.
Close it when the "Repay" section is empty, or when the user ends the emergency.

## 1. Decision

| Item | Value |
|---|---|
| Asked by | Project owner, 2026-12-17 |
| Why | Faculty demo at short notice: show about 40% of the product, plus four required testing deliverables |
| Window | One 5-hour session (token budget). Work in priority order (section 4); stop cleanly when time runs out |
| Target | About 22 of about 45 user-visible features working on the local stack (14 already existed) |
| What is skipped for now | Remaining P1 rows (P1-09, P1-18..21, P1-23..25), all of P2, P3-01..12, P4-01/02/12, P7, P8 |
| What is NOT relaxed | HARD RULE (no commits or pushes), invariants 1-11, tests first with catalogue IDs, never editing a specified case, `make verify-fast` after each feature, `make verify` + `make verify-e2e` at the end, P1-17 security gates |

## 2. Rules for emergency work

1. Build on the current code layout (routers, `app/domain`, `app/db/models.py`). Do not wait for the P2 services and
   repositories or the P3 schema split. Keep the new logic in pure domain modules, so P2 can move it without rewriting it.
2. A task's dependencies in TASKS.md may be unmet. Every such case is listed in section 8 (Repay).
3. Each feature: catalogue cases first (failing), then code, then `make verify-fast`, then a Postman folder, an E2E case
   where the flow is user-facing, then update the progress table (section 4) and the log (section 10).
4. Schema changes go through Alembic only, each with an `alembic downgrade -1` test, and are recorded in section 6.
5. New dependencies must be permissive and under 1 MB; others need the user's OK first (CLAUDE.md step 8).
6. Ledger: a feature finished here gets status `done` in TASKS.md only if its full AC is met. Otherwise it stays
   `wip`, and its leftover goes in section 8.

## 3. Interpretations (confirm or correct)

- (Deferred by the user 2026-12-17.) **OAuth** = Google sign-in (P3-15) and safe account linking (P3-16). Facebook (P3-17) only if time remains, behind
  `FEATURE_FACEBOOK_LOGIN` (off).
- **Domain verification** = checking the email domain at sign-up (P3-13): syntax, disposable-domain blocklist, MX / null-MX
  DNS lookup with a 2 s timeout, typo hints. It does not probe mailboxes over SMTP. Verifying the sending domain (Brevo
  SPF/DKIM) is an operations task, documented only (P3-14 note).

## 4. Scope and progress (priority order)

St: todo | wip | done | cut. "Cases" are the catalogue IDs in docs/testing/ that each feature must pass.

| # | St | Feature | Task | Cases | DB change |
|---|---|---|---|---|---|
| T1 | done | SonarQube local server + scan (teacher) | new | - | - |
| T2 | wip | httpx missing from runtime requirements | P1-22 | REG row | - |
| A1 | done | Email domain check at sign-up (disposable, MX, typo hints) | P3-13 | UT-EMAIL-001..010, API-EMAIL-001/002, SEC-EMAIL-002, E2E-AUTH-004 | none (in-process DNS cache) |
| A2 | done | Verification v2: code + link, resend cooldown, attempts; forgot / reset password | P3-14 | UT-EMAIL-011/012, API-EMAIL-003..011, SEC-EMAIL-001/003, E2E-AUTH-001/006 | M-0009 |
| A3 | cut | Google sign-in (OIDC code + PKCE, state, nonce) | P3-15 | UT-OAUTH-001..005, API-OAUTH-001..005/009, SEC-OAUTH-001/002, IT-OAUTH-001, E2E-AUTH-005 | M-0010 |
| A4 | cut | Account linking (link/unlink, last-method protection) | P3-16 | UT-OAUTH-006/007, API-OAUTH-006..008, SEC-OAUTH-003 | uses M-0010 |
| F1 | todo | Post text per platform + one price formatter (৳1,000) | P5-12 | per catalogue | none |
| F2 | todo | Palette engine with WCAG contrast | P5-07 | per catalogue | none |
| F3 | todo | Rule registry + readability checks | P6-01/02 | per catalogue | none (results kept in the existing verification_checks table) |
| F4 | todo | Fact checks: price, offer maths, offer date | P6-03 | per catalogue | none |
| F5 | todo | Scorecard UI; Approve disabled while red | P6-07 | per catalogue | none |
| F6 | todo | Brand profile: vision, traits, palette, contact, word rules | P5-01 | per catalogue | M-0011 |
| F7 | todo | Procedural background fallback | P5-08 (part) | per catalogue | none |
| F8 | todo | Login and AI rate limit (429) | P2-09 | per catalogue | none (in-process, see Repay) |
| F9 | cut | Facebook login (flag off) | P3-17 | API-OAUTH-* with provider facebook | uses M-0010 |
| F10 | todo | Data export + account deletion | P7-09 | per catalogue | none |
| Z | todo | Final: `make verify`, `make verify-e2e`, `make verify-security`, Sonar rescan, evidence | - | all above | - |

If time is short, cut from the bottom of the table first; T1, T2, A1 and A2 are never cut.
A3, A4, F9 (OAuth) cut by the user on 2026-12-17: deferred to P3-15..17, M-0010 not created, authlib not added.

## 5. Teacher deliverables

| Deliverable | Where | How to show it | Status |
|---|---|---|---|
| Unit tests + coverage | backend/tests (pytest + coverage, gate 85% / domain 95%); web/src (Vitest) | `make coverage` gives reports/coverage/index.html; `cd web && npx vitest run --coverage` gives web/coverage/ | backend: exists; web coverage report: todo |
| E2E (Selenium) | tests/e2e (page objects, desktop + mobile, screenshots, Allure) | `make verify-e2e` or `make demo-tests` (visible browser) | exists; add E2E-AUTH-004/005/006 and scorecard |
| API testing (Postman) | tests/postman/AdBanao.postman_collection.json + environments | Newman report in reports/newman/; import the collection into Postman | exists; add folders for A1-A4, F1-F10 (positive + negative) |
| SonarQube | compose.sonar.yml (Community, local) + sonar-project.properties + scripts/sonar.sh | `make sonar-up`, `make sonar-token` (once), `make sonar`; dashboard http://localhost:9000/dashboard?id=adbanao; the scan also writes reports/sonar/summary.json and the SonarQube section of reports/index.html | 2026-12-17: Quality Gate PASSED; 0 bugs, 0 vulnerabilities, 0 smells, A/A/A, coverage 90.1%, duplication 0.7% |

SonarQube prerequisites (user, once): Docker daemon running; on Linux `sudo sysctl -w vm.max_map_count=524288`.
Coverage inputs: backend `coverage.xml` (pytest-cov), web `lcov.info` (Vitest). The Sonar token goes in `.env` only (invariant 8).

## 6. Database changes (for the teacher)

### Baseline (existing, 0001-0008)
Tables: users, user_sessions, activity_events, brands, products, ads, verification_reports, verification_checks,
stored_files. Migrations: 0001 initial schema, 0002 brand owner, 0003 admin roles + activity, 0004 admin secret word,
0005 stored files, 0006 ad scene, 0007 email verification (columns on users), 0008 user avatar.

### Emergency migrations (planned; fill in "Done" with the date and the tested downgrade)

| Id | Name | Change | For | Downgrade tested | Done |
|---|---|---|---|---|---|
| M-0009 | one_time_codes | new table one_time_codes(id, user_id FK cascade, purpose CHECK in (email_verify, password_reset), token_hash unique, attempts, expires_at, used_at, created_at); index (user_id, purpose) | A2 | yes: test_0009 (up, down to 0008, up) on SQLite; PostgreSQL run waits for Docker | 2026-12-17 |
| M-0010 (deferred) | oauth_accounts | new tables oauth_accounts(id, user_id FK, provider CHECK, subject, email, email_verified, linked_at, last_used_at, UNIQUE(provider, subject)) and oauth_requests(id, state_hash UNIQUE, nonce_hash, code_verifier, provider, redirect_after, expires_at); users.password_hash becomes nullable (Google-only accounts) | A3, A4, F9 | - | - |
| M-0011 | brand_profile | new columns on brands: vision (<=300), traits (JSON, <=3), style_text, palette (JSON, 1-5 hex), font_pair, words_always (JSON), words_never (JSON), contact_whatsapp, contact_page, delivery_area | F6 | - | - |

The users.email_code_* columns from 0007 stay until P3-11 (contract step), so the old flow keeps working during the change.

### How to show the database
- Live tables: `make db-up && make db-viewer` opens Adminer at http://localhost:8080 (PostgreSQL; credentials from .env).
- Migration chain: `cd backend && alembic history --verbose` and `alembic current`.
- ERD: `scripts/db_erd.py` (stdlib only) writes reports/db/erd.md (a Mermaid diagram from SQLAlchemy metadata), plus
  reports/db/migrations.md (this table). The script is todo with T1. It is an early, partial P3-12.
- Proof of reversibility: `alembic downgrade -1 && alembic upgrade head` for each new migration (log in section 10).

## 7. Dependencies added in the emergency

| Package | Licence | Size | Why | User OK |
|---|---|---|---|---|
| email-validator | Unlicense | small | A1 syntax, normalisation | named in the P3-13 phase file |
| dnspython | ISC | ~0.3 MB | A1 MX lookup | named in the P3-13 phase file |
| itsdangerous | BSD | small | A2 signed links: not used (random 256-bit tokens stored as SHA-256 do the same without a new secret); removed again | - |
| authlib | BSD | ~0.5 MB | A3 OIDC, JWKS (deferred, not added) | - |
| httpx (runtime) | BSD | small | T2 | P1-22 |
| SonarQube Community (Docker image, not a Python or npm dependency) | LGPL-3.0 | ~800 MB image | T1 | needs user OK |

Google OAuth client (user, free, no card): Google Cloud Console, then OAuth consent screen (External, Testing, add test
users), then Credentials, OAuth client ID, Web. Redirect URI: `http://localhost:8000/api/v1/auth/oauth/google/callback`.
Put GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in `.env` only. Tests use tests/support/fake_idp.py and need no keys.

## 8. Repay (debt created by the emergency; each line names the task that clears it)

- Emergency features call the DB from routers and domain helpers: move them into services and repositories (P2-03..07).
- one_time_codes and oauth_accounts were created before the identity split: fold them into the P3-02 design and drop
  users.email_code_* (P3-11).
- Brand profile columns live on brands: move them to the P3-04 normalised tables (P5-01 remainder).
- Rate limiter is in-process: replace it with the Postgres limiter (P2-09 remainder).
- Rule results are stored in verification_checks: move them to verification runs and findings (P3-08, P6-01 remainder).
- Frontend pages built in the current layout: move them to features/ (P4-01..04).
- P1-22: built-image check (request from the Docker image) not run, Docker off: run it in Z, then mark P1-22 done.
- A1/P3-13: duplicate sign-up by canonical Gmail form is computed (UT-EMAIL-010) but not enforced at sign-up: needs a
  canonical_email column (P3-02). Weekly blocklist-refresh Action not written (P3-13). DNS cache is in-process (P3-13).
- A2/P3-14: typed 6-digit codes still live on users.email_code_*; only links use one_time_codes (move in P3-02). No per-IP
  rate limit on verify/forgot yet (P2-09). Links are built from the request address; behind Render's proxy uvicorn
  needs --proxy-headers so they say https (P8-04). Mailjet fallback and Brevo sender docs not written (P3-14).
  Reset pages are plain React state, not React Hook Form + Zod, and have no Vitest tests (P4-04).
- Sonar: web coverage is measured on all of src/ for the dashboard only; the 80% gate still covers features/ and shared/.
- Sonar: frontend/ is excluded from duplication and coverage, web/src/legacy from coverage (same rule as vite.config.ts);
  both stay in the bug/vulnerability/smell analysis. Remove these exclusions with the pages in P4-12.
- Old frontend/ pages load Tailwind from frontend/vendor/ (vendored, MIT) instead of the CDN; delete with them (P4-12).
- (add a line for every shortcut taken)

## 9. Process checklist per feature (copy into the log)

[ ] cases read · [ ] tests written and failing · [ ] code · [ ] verify-fast green · [ ] migration up/down/up (if any) ·
[ ] Postman +/- cases · [ ] E2E (if UI) · [ ] section 4 status · [ ] section 6/8 updated · [ ] suggested commit message

## 10. Log (newest first; one line per step)

- 2026-12-18 P1-19 regression proofing done at the user's request (outside section 4's order). See LEFTOVERS P1-19.
- 2026-12-17 P1-18 evidence site done at the user's request (outside section 4's order; serves item Z): `make evidence` ->
  reports/site/ (Allure 3, coverage, traceability, Newman, Schemathesis, security), opens offline. See LEFTOVERS P1-18.
- 2026-12-17 Sonar on the report page: scripts/sonar_report.py (run by `make sonar`) saves gate, conditions and measures
  to reports/sonar/summary.json and rebuilds reports/index.html, whose new SonarQube section reads it (2 tests).
- 2026-12-17 Sonar issues resolved (user: "resolve the issues"): 5 vulnerabilities, 19 bugs, 32 smells -> 0/0/0, gate PASSED
  on new code (coverage 100%, duplication 0%, violations 0). Changes: DATABASE_URL default without credentials; Tailwind
  vendored for frontend/; https-safe dev API URL; CORS outermost; linear regexes (email, prices, percent, code fences);
  invalid `font: ... inherit` CSS; title/lang; table <th>; heading text; label text; void for fire-and-forget promises;
  determinism tests compare two runs. Found and fixed: test_email_verification.py had no table setup (failed alone).
  verify fast green (798 + 76), verify e2e green (newman 219, selenium 13, mobile 11).
- 2026-12-17 T1 done: SonarQube scan: Quality Gate PASSED; coverage 56.4% (backend + all of web/src), 799 tests, 14,654
  lines, duplication 7.3%, bugs 19, vulnerabilities 5, smells 32, hotspots 0. Run with newgrp docker (group added this session).
- 2026-12-17 verify e2e PASS (local stacks): newman 219, selenium 13 (+1 skip), mobile 11 (+3 skip); includes E2E-AUTH-004/006
  and the Email policy / Password reset folders. First run failed: stale web/dist (fixed by `sh scripts/web_linux.sh build`)
  and Newman's ../tests path in the copy (tests link added). SonarQube up; admin password and token in .env; first scan running.
  A1 and A2 done here; P3-13/P3-14 stay wip in TASKS.md for the leftovers in section 8.
- 2026-12-17 A2 built: domain/one_time_codes.py, services/one_time_links.py, migration 0009 one_time_codes, link in the
  confirmation email (GET /auth/email/verify-link, 303), resend 1/min + 5/day with Retry-After, POST /auth/password/forgot
  (202, same answer) and /auth/password/reset (204, sessions revoked, single use), React /next/forgot and /next/reset (EN/BN),
  "Forgot password?" link. Tests: UT-EMAIL-011/012, API-EMAIL-003..011, SEC-EMAIL-001/003, IT-DB-001 (0009), E2E-AUTH-006,
  Postman "Password reset". verify fast green (798 + 76 web).
- 2026-12-17 Web checks on Linux: scripts/web_linux.sh keeps a Linux copy in ~/.cache/adbanao-web-linux/web (outside the
  repo; oxlint skips git-ignored folders); verify: venv/bin/python scripts/verify.py fast --web ~/.cache/adbanao-web-linux/web.
- 2026-12-17 T1 prepared: compose.sonar.yml, sonar-project.properties, scripts/sonar.sh (token + scan), make sonar-up /
  sonar-token / sonar. Waiting for the Docker daemon.
- 2026-12-17 A1 built: domain/email_policy.py (pure), providers/dns.py (dnspython, 2 s, 1-day cache), services/email_policy.py,
  sign-up 422 codes disposable_email / undeliverable_domain / special_use_domain / email_typo (+ confirm_email_domain),
  CC0 blocklist in app/data, sign-up form messages EN/BN + "Did you mean" buttons, UT-EMAIL-001..010 (27), API-EMAIL-001/002,
  E2E-AUTH-004, Postman folder. verify fast: backend all green (780); web steps blocked by Windows node_modules.
  Another session (Phase P1-11) works in the same tree; it refactored check() for lint; I replaced its noqa with a constant.
- 2026-12-17 T2: httpx, email-validator (+dnspython), itsdangerous added to requirements.in, locks recompiled; REG-018 test fails on the old lock, passes now. Linux venv at venv/ (py3.12).
- 2026-12-17 OAuth (A3, A4, F9, M-0010) cut by the user; sign-in scope is now A1 + A2.

- 2026-12-17 Opened. Scope agreed: 40% target + OAuth + email domain check + the four teacher deliverables + DB evidence.
