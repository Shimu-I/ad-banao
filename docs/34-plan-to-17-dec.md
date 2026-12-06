# Plan to 17 December 2026

Written 5 Dec 2026. Twelve days left. This plan says where we are, what is realistic, and the order of work.

## Where we are today

| Area | State |
| --- | --- |
| Live site | https://adbanao.onrender.com (Render free + Neon free), auto-deploys when all checks pass |
| Backend | Sign up, sign in, profile, brands, products, photo upload, admin API, 400+ tests, SQLite + PostgreSQL in CI |
| Home page | React `/next/`, old design ported exactly, pixel check on every PR |
| Other pages | Sign-in/up, profile, dashboard, create, admin and admin sign-in are **still old HTML/CSS/JS** in `frontend/` |
| Admin | Works (users, activity, suspend, role, CSV). Needs a full pass and browser tests |
| Ad generation | **Not started** (A1-A7). Branches exist: 24 `feature/*` branches, see `FOR_TEAM_MEMBER.md` |
| Verification | Not started (V1-V6) |
| Testing | Unit, API (pytest), Playwright end-to-end in CI. Postman, Selenium, live smoke test not yet |

## What "100%" can honestly mean by 17 Dec

Everything in the roadmap (37 goals) is not realistic in twelve days for one owner and Claude. Proposed meaning of "done":

**Must be working live (the demo):**
1. All pages in React: sign in, sign up, profile, dashboard, create, admin sign-in, admin.
2. Two demo users (one normal, one admin) created by one command and documented.
3. Ad generation end to end: product form -> description + ad text -> one rendered image ad (3 templates, square/story/banner) -> edit text/price/photo -> re-check -> approve -> download.
4. Verification: price/details check, OCR check, unsupported-claim check, report with Verified / Issue found / Cannot verify, re-run after every edit.
5. Tests: unit, API, Postman (Newman in CI), Selenium (sign-up/sign-in/profile), end-to-end, live smoke test after deploy, one-command report.

**Stretch (only if time is left):** AI-written designs with a free Groq/Gemini key, background removal (rembg), password reset email, nightly backup, Python 3.15, PostgreSQL 19 on Neon.

## Order of work (small PRs, each merged and live)

| Days | Work | Branches |
| --- | --- | --- |
| 5-6 Dec | Demo users command + docs. React: sign-in/sign-up page, then profile | `feature/u3-signin`, `feature/u4-profile` |
| 7-8 Dec | React: dashboard, admin sign-in, admin console (full: users, activity, suspend, roles, CSV, charts). Delete old HTML | `feature/u5-dashboard`, `feature/s1-admin` |
| 8-10 Dec | Ad engine A1-A4: scene schema, fonts (Bangla shaping), renderer, 3 templates, 3 sizes | `feature/a1-scene` ... `feature/a4-templates` |
| 10-12 Dec | A5-A7 saved ads, versions, edit API, resize/switch/replace photo. Create page in React connected to it | `feature/a5-ad-storage` ... |
| 12-14 Dec | V1-V5 verification and report; V6 approve and export; edit -> re-check loop | `feature/v1-prices` ... `feature/v6-approval` |
| 14-15 Dec | Tests: Postman + Newman, Selenium, live smoke test, `make report` | `feature/t2-postman`, `t3-selenium`, `t4-smoke-test` |
| 15-16 Dec | Freeze features. Bug fixes, mobile pass, demo rehearsal, update docs | - |
| 17 Dec | Faculty review | - |

Risks: ad rendering of Bangla text, OCR accuracy, Render free sleeping (first load is slow: open the site 5 minutes before the demo), and any red check blocking deploys.

## Rules while we work
- One small goal per PR, CI green, merge, pull. Reports say what is tested and what is not.
- Free tiers only, no card, no domain. No secrets in the repo.
- Demo user passwords are for the demo only and are set by a command, never shown in the README of a public deploy.
