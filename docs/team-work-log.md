# Team work log

One place that records **who pushed or merged what, and when**, in date order, with the features each piece
added, what conflicted with `step-01-repo-setup` (the working/deploy branch), and whether it still works.

*Written 20 Dec 2026 from the git history, pull requests, CI runs and Render logs. Dates are 2026, UTC unless marked.
When this file and the code disagree, the code is right; please fix this file.*

## 1. Who is who

| Person | GitHub | Commits on the main line | What they did |
| --- | --- | --- | --- |
| Jasmin Sultana Shimu | `Shimu-I` | 52 (6 Dec to 20 Dec, daily) | The product: backend, AI, React pages, CI, most PRs. Claude sessions that she runs also push under her account (branches show author "Claude"). |
| Chowdhury Naqib Bin Ershad | `CrankyBuddy` | 1 (squash of #149, 19 Dec) | Quality gates, test framework, approval flow, email policy, password reset, documentation overhaul. |
| Nafisa | `Nafisa-15` | 1 (17 Dec) | Housekeeping: keeps local agent notes out of git. Branch `Nafisa`. |
| "Team Possible" Claude threads | opened under `Shimu-I` | #150, #151 (19 Dec) | Fix-ups after #149, and the Create/Home/sign-in pages rewritten in React. |

Only one pull request came from someone other than the owner: **#149 by CrankyBuddy**.

## 2. Timeline of other members' pushes and merges

| Date | Who | What | Where |
| --- | --- | --- | --- |
| 17 Dec 00:10 (+0600) | Nafisa-15 | `4886552 chore: keep local agent notes out of git (P1-07)`. Adds 9 lines to `.gitignore`. | branch `Nafisa`, merged into `step-01-repo-setup` |
| 18 Dec 18:52 | CrankyBuddy | `bed66e8` the feature commit (480 files). | branch `chore/p0-p1-quality-testing` |
| 18 Dec 19:04 | CrankyBuddy | `e98d7d8` merge of `step-01-repo-setup` into his branch (this is where he resolved the conflicts). | same branch |
| 18 Dec 19:05 (19 Dec 01:05 Bangladesh) | CrankyBuddy | Opened PR **#149**. | GitHub |
| 18 Dec 19:06 | CrankyBuddy | **Merged #149** one minute later as squash commit `e024fdb` ("chore: quality gates, test framework, approval flow and docs overhaul (P0-03, P1-12)"). No checks were waited for. | `step-01-repo-setup` |
| 19 Dec | "Team Possible" thread | **#150** fix-ups after #149 and **#151** React Create/Home/sign-in, merged in that order. | `step-01-repo-setup` |
| 21 to 22 Dec | Owner, with a Claude thread | #182 admin pages, #183 notifications, #184 password reset, #185 problem reports, #186 ZAP fix, #187 to #189 backup, delete and import, #188 Bangla Terms and Privacy, #190 UI polish and notification overlay, #191 smoother loading, #192 home-page bell, #193 page transitions, plus this documentation refresh. Merged only when every check was green; each deployed to Render by hand. | `step-01-repo-setup` |

## 3. Chowdhury Naqib Bin Ershad (CrankyBuddy): PR #149 in detail

**Size:** 2 commits, 480 files changed, +61,492 / -6,789 lines (238 added, 197 modified, 3 removed, 42 renamed).
Much of the web diff is Prettier re-formatting of existing files, not behaviour changes.

### 3.1 Product features

- **Approval flow (server side).** `POST /ads/{id}/approve` records the hash of the ad's content. It is refused unless the latest check passed.
  `GET /ads/{id}/download` is refused with **409** until the *current* version is approved. Any edit, redraw, or photo change clears the approval
  (`approved_content_hash`/`approved_at` reset in `backend/app/api/v1/ads.py`). Marked `TODO(P3-07)`: later approval moves to immutable ad versions.
- **Create page** shows the verification result and an Approve step before download.
- **Email policy.** Syntax check, MX (DNS) check, and a disposable-domain blocklist of 11,752 lines
  (`domain/email_policy.py`, `services/email_policy.py`, `providers/dns.py`, data files for block/allow lists).
- **One-time links.** Emailed links for email confirmation and password reset. Only the SHA-256 of the token is stored, single use, with expiry and an attempt counter.
  Migration `0009_one_time_codes` creates table `one_time_codes` (purposes `email_verify`, `password_reset`).
  Endpoints: `POST /auth/email/send`, `POST /auth/email/verify`, `POST /auth/password/forgot` (202), `POST /auth/password/reset` (204).
  New pages `/forgot` and `/reset` (`PasswordReset.tsx`).
- **Security hardening.** Signing in revokes the old session; `X-Content-Type-Options: nosniff`; 413 for oversized request bodies (`middleware.py`).
- **AI/image:** background removal behind a feature flag; Groq default model `openai/gpt-oss-120b`; an AI smoke script; large-photo memory check; `httpx` added for Docker.

### 3.2 Backend quality

ruff format plus wider rules, mypy strict on `backend/app`, Google-style docstrings, a `TODO(task-id)` checker, import-linter layer contracts
(domain / services / api).

### 3.3 Testing and evidence

- Test catalogue IDs with a traceability matrix (`scripts/traceability.py`).
- `scripts/verify.py` with stages fast / full / e2e / security; `make verify`, `make verify-e2e`.
- Factories, a Postgres rollback fixture, fakes for AI, mail, DNS and OAuth (`api/v1/testing.py` only on test builds).
- API suite with Schemathesis; Selenium suite on `compose.test.yml`; Postman/Newman collection; golden-image tests for rendered ads; mutation testing (83.3% on the domain layer); Allure evidence site.
- About 107 test files (+8,338 lines in `backend/tests`), 27 under `tests/`.

### 3.4 CI and tooling

New workflows: `commit-messages`, `docs`, `evidence`, `mutation`, `security` (Semgrep, pip-audit, osv-scanner, npm audit, gitleaks, Trivy, Hadolint, ZAP).
Also: PR template, `CODEOWNERS`, Renovate, pinned lock files, coverage gates, licence checker, Prettier on `web/src`, SonarCloud config, `lychee.toml` link checker.
Commit subjects must be Conventional Commits `type(scope): text (task-id)`.

### 3.5 Documentation

Docs consolidated into `docs/01-product.md` to `docs/10-security-and-privacy.md` plus `glossary.md`; the older documents moved to `docs/archive/`; ADRs 0009 to 0013 added.

### 3.6 Where the changes are (by area, feature commit `bed66e8`: 469 files, +59,437 / -6,315)

| Area | Files | Lines | Notes |
| --- | --- | --- | --- |
| `backend/app` | 70 | +14,466 / -669 | `auth.py` (+202/-62), `ads.py` (+87), `middleware.py`, `models.py`, new `one_time_codes.py`, `records.py`, `schemas/types.py`, `providers/dns.py`, `api/v1/testing.py` |
| `backend/tests` | 107 | +8,338 / -297 | 49 unit files, 18 integration, 10 api, 21 golden pictures, support code |
| `scripts` | 41 | +6,081 | see 3.9 |
| `docs` | 64 | +1,966 | consolidation, ADRs 0009 to 0013 |
| `tests` (Selenium + Postman data) | 27 | +3,791 | `tests/e2e/` (admin, ads, auth, i18n, regressions, security, smoke) |
| `postman` | 60 | +992 | Newman collection, fixtures |
| `tools` | 3 | +2,174 | Allure setup |
| `.github` | 11 | +514 / -261 | workflows, `CODEOWNERS`, `renovate.json` |
| `backend/alembic` | 10 | +73 / -22 | migration 0009 and lint fixes |
| `web/src` | 39 | +16,574 / -4,251 | **almost all Prettier re-wrapping of the frozen `legacy/` files.** His real web changes are small: `PasswordReset.tsx` (154), `test/static-checks.test.ts` (52), `pw.*` words in `locales/en.ts` and `bn.ts` (51 each), `Privacy.tsx` (35), `api/client.test.ts` (27), `router.tsx` (6) |

Correction to the first version of this file: the merge commit `e98d7d8` is 20 files, +5,531 lines; the large Admin, Dashboard,
Profile and AppHeader numbers in the PR belong to the React pages that came in from main when he merged, not to his own edits.

### 3.7 Conflicts with the main branch and how he resolved them (commit `e98d7d8`)

| File | Resolution |
| --- | --- |
| `.github/workflows/backend-ci.yml` | kept his version; `make verify-e2e` replaces the old separate e2e steps |
| `scripts/e2e_admin_page.py`, `scripts/e2e_auth.py` | removed (covered by the new Selenium suite) |
| `.gitignore` | kept both sides |
| `web/src/router.tsx` | merged: his `/forgot`, `/reset` plus the existing `/profile`, `/dashboard`, `/admin`, `/admin-login` |
| React files from the main side | merged, then Prettier-formatted |
| `scripts/e2e_ad.py`, `selenium_auth.py`, `visual_pages.py` | brought up to the new lint rules |

He reported two known issues in the PR: 20 golden-image tests failing (UT-RND-004, open item P1-31), and that
**merging deploys to Render and migration 0009 runs on the live database**.

### 3.8 Review state at merge

SonarCloud's Quality Gate failed, and GitHub code scanning flagged a gitleaks "basic auth in curl" finding in `scripts/sonar.sh`. The PR was merged anyway one minute after opening.

### 3.9 Second-pass read: scripts, workflows, middleware, tests

Read from the code on `step-01-repo-setup` after the first version of this file was written.

**Runner and gates (`scripts/`)**

| Script | What it does |
| --- | --- |
| `verify.py` | One runner for every check, the same locally and in CI: stages `fast`, `full`, `e2e`, `security`, `evidence`, `demo`. Each step writes JUnit XML and a log under `reports/`, and the run ends with `reports/summary.md`. |
| `security_gate.py` | Runs one scanner (Semgrep, pip-audit, osv, gitleaks, Hadolint, Trivy, ZAP baseline/API), keeps the findings the gate counts, drops those covered by an unexpired exception, fails on expired or unused exceptions. Reads `docs/testing/security.md`. |
| `traceability.py` | Every catalogue case due in a finished phase must have a test, every test must carry a case ID, every ID must exist. Reads the tables in `docs/testing/*.md` and `docs/agent/TASKS.md`. |
| `mutation_score.py` | mutmut on `backend/app/domain`, gate at 80% killed (he reports 83.3%). |
| `check_coverage.py` | Backend branch coverage at least 85%, domain at least 95%. |
| `check_todos.py` | Every TODO/FIXME must name a task, e.g. `TODO(P3-07)`. |
| `check_licences.py` | Dependency licences against an allow-list; exceptions in `tests/licence-exceptions.txt`. |
| `check_commit_msg.py` | Conventional Commits with a task id at the end of the subject. |
| `approve_goldens.py` | A changed golden picture becomes the new golden only when a person approves it with a reason (logged in `backend/tests/goldens/APPROVALS.md`). |
| `demo_tests.py` | "Evaluator mode": runs every suite in order with banners, visible browser, builds `reports/index.html`. |
| `image_runtime_check.py` | Starts the Docker image with production settings against a throw-away Postgres and checks migrations, health routes, request ids, non-root user, unsafe settings refused. This is the `docker-image` job. |
| `evidence_site.py`, `s3_test_server.py`, `sonar.sh` | Evidence website from `reports/`; local S3 (moto) for storage tests; local SonarQube. |

Makefile targets he added include `verify-fast`, `verify`, `verify-security`, `image-check`, `evidence`, `mutation`,
`goldens-review`, `goldens-approve`, `demo-tests`, `traceability`, `docs-links`, `commit-messages`, `test-pg`, `sonar`.

**Workflows (`.github/workflows/`)**

| Workflow | When it runs |
| --- | --- |
| `commit-messages` | every pull request (title and each commit) |
| `docs` | pull requests and pushes: lychee link check |
| `security` | pull requests, pushes, daily 02:30 Dhaka; ZAP in its own job; uploads SARIF to GitHub code scanning |
| `evidence` | pushes and on demand: all suites then the Allure/evidence site |
| `mutation` | weekly, Monday 03:00 Dhaka |
| `renovate.json` | Monday mornings, 3-day release delay, security alerts at any time |

`CODEOWNERS` currently names only `@Shimu-I`, including for `/docs/testing/`, `/backend/tests/`, `/.github/` and `/backend/alembic/`.

**Middleware (`backend/app/core/middleware.py`)**

- `RequestIdMiddleware`: gives every request an id, returns it in a header, writes one access-log line (path only, never the query string).
- `BodySizeLimitMiddleware`: a declared `Content-Length` over the limit is answered 413 `too_large` at once; a chunked body is counted while read and stopped at the limit.
- `SecurityHeadersMiddleware`: adds `X-Content-Type-Options: nosniff`.

**Test-only routes:** `api/v1/testing.py` mounts `/test/mail/latest` and similar only when `APP_ENV=test`; elsewhere they answer 404 (case SEC-AUTHZ-006). The Selenium and Newman runs read confirmation mail from there.

**Tests:** `backend/tests/` has `unit` (49 files), `integration` (18), `api` (10, Schemathesis), `goldens` (21 files), `support` (fakes and factories) and `evaluation`;
`tests/e2e/` has Selenium page objects and journeys; `tests/postman/` has the Newman collection with CI, local and live environments.

**Noted while reading (not bugs I proved):**
- `CODEOWNERS` lists a single owner, so required reviews cannot be met by anyone else until more handles are added (branch protection is task P8-02).
- `scripts/sonar.sh` was flagged by gitleaks on #149 (curl with basic auth); it writes secrets only to `.env`.
- `docs/agent/TASKS.md` (task ledger) is also not in the repository, so traceability and `check_todos` only run in a reduced form in CI until it is committed.

## 4. What broke after #149 and who fixed it

| Problem | Cause | Fixed by |
| --- | --- | --- |
| React pages lost their `data-testid` hooks; "Email confirmed" notice gone | his Selenium tests expected hooks; the merge dropped them from React Dashboard/Admin/AppHeader | **#150** restored them |
| Golden ad images did not match | renderer output changed | **#150** redrew them |
| Playwright not pinned, NUL character in email gave a 500, E2E stale-element waits | tooling gaps | **#150** (hash-pinned Playwright, 422 for NUL, wait fix) |
| `Render never auto-deploys` | autoDeploy "checksPass" needs *all* checks green; `verify`, `security`, `links`, `docs` are red | manual deploys via the Render API after checking `docker-image` and `end-to-end` pass |
| `verify`, `security`, `links`, `docs` red on main | the folder `docs/testing/` was never committed (it is git-ignored on his machine). Traceability, the security gate, lychee and a backend test (`test_docs_have_no_broken_links`) all read it | **open**, see section 6 |
| #148 (page-kind marker) now conflicts | `router.tsx`, home/create pages changed underneath it | **open**, needs a rebase |

## 5. Does each #149 feature still work on main?

| Feature | Evidence | Status |
| --- | --- | --- |
| Approval and download 409 | backend tests; Selenium and Newman suites in the `end-to-end` job pass on main | works (CI) |
| Email policy (syntax/MX/disposable) | backend tests; Schemathesis (58) pass | works (CI) |
| One-time links, forgot/reset pages | backend tests; `PasswordReset.tsx` in the web build and tests | works (CI); **real email delivery not tested** (needs the mail provider approved) |
| Migration 0009 | Render logs show "Applying database migrations..." on each deploy since #149 and the site is live with no errors | applied |
| Security headers, 413 limit | backend tests | works (CI) |
| Quality gates (ruff, mypy, import contracts, TODO tags, web typecheck/lint) | green on main | works |
| Backend tests | 1219 pass, 1 fails (`test_docs_have_no_broken_links`, missing `docs/testing/`) | works except the docs link test |
| Security gate, traceability, links, docs checks | red | **fail only because `docs/testing/` is missing** |
| Golden images | fixed by #150 | works |

Not yet tried by hand on the live site: sign-up with a bad or disposable email, the approve then download flow, `/forgot` and `/reset` end to end.

## 6. Merge-conflict status

- **#149 is already merged** (19 Dec). Nothing is left to merge and there are no conflicts between it and `step-01-repo-setup`.
- The only open pull request with conflicts is **#148** (mine). It must be rebased; its expected page list changes because Home and Create are now React.
- To turn main green: CrankyBuddy commits `docs/testing/` (`git checkout -b add-docs-testing origin/step-01-repo-setup; git add -f docs/testing; git commit; git push; open a PR`). After that, Render can auto-deploy again.

## 7. Jasmin Sultana Shimu (and her Claude sessions): main milestones

- 6 to 17 Dec: project foundation, rename to AdBanao, Postgres in CI/Compose, AI plan and ad engine ADR, ad tools list, Canva-style editor, AI backgrounds, auth, admin console, profile checks.
- 18 to 19 Dec: React Dashboard/Admin/Profile; merged #150 and #151 (Team Possible fix-ups and React Create/Home/sign-in).
- 19 to 20 Dec: #152 faculty suggestion (Facebook page/group posting), #153 hero behaviour test (40/40), #154 email gate as a React component, #155 Terms and Privacy pages, #156 lint fixes and CI failure printing.

## 8. How to keep this file up to date

Add one row to the timeline in section 2 and one section per person for every push or merge that is more than a small fix:
date, name, branch/PR, what changed, what conflicted, whether it still works.
