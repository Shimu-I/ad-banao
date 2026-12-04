# Project tracker

The one-page view: what we are building, how far we are, what is next, what Claude can do alone and what needs a person. The detailed log, test reports and decisions are in [PROGRESS.md](PROGRESS.md). The goals themselves are in [07-roadmap.md](07-roadmap.md). Who does what in the team: [23-team-roles.md](23-team-roles.md).

Last updated: 2026-12-04 (Asia/Dhaka)

## Mission

AdBanao turns the details and photo a business enters **once** into a finished **image ad**, the **product description** and the ad text. Every part is **checked** (Verified, Issue found or Cannot verify), the ad stays **editable**, every edit is **checked again**, and a **human approves** before export.

The first working version (MVP) is done when one person can: fill one form, get an ad image with description and text, edit it, see the checks, fix issues, approve and export. Today the foundation exists. The product itself does not yet.

## Scoreboard

<!-- scoreboard:start -->
**50 goals in total: 10 done, 9 partly done, 31 not started. About 29% by goal count.**

| Milestone | Done | Partly | Not started | Goals |
| --- | --- | --- | --- | --- |
| M0 Foundation | 7 | 2 | 0 | 9 |
| M5 Production base | 3 | 2 | 5 | 10 |
| M6 Faculty review on 17 Dec 2026 | 0 | 1 | 3 | 4 |
| M1 Ad engine | 0 | 0 | 7 | 7 |
| M2 Verification | 0 | 0 | 6 | 6 |
| M3 Interface | 0 | 4 | 7 | 11 |
| M4 Ship | 0 | 0 | 3 | 3 |

Done: F1, F2, F3, F4, F7, F8, F9, P3, P4, P5
Partly done: F5, F6, P6, P9, T1, U1, U2, U3, U11
<!-- scoreboard:end -->

Goals are not equal in size. The goals still ahead (ad engine, verification, the screens) are the largest, so the real share finished is smaller than the percentage suggests.

**Live now:** https://adbanao.onrender.com (Render free plan, Docker, Neon PostgreSQL in Singapore, deployed 2026-12-04). It sleeps after 15 minutes idle and takes about a minute to wake. The owner confirmed the home page loads; sign-up, sign-in and the rest on the live address are not yet tried.

**What a user can do today:** create an account, sign in and out, edit a profile on real pages (home, sign in and sign up, profile). An admin can sign in on a separate page and see users and activity. Brands and products exist in the API only. **No ad can be made yet.**

## Faculty deadline: 17 December 2026

The faculty wants about **50% of the work** shown on 17 December and wants to see testing on request (unit, integration, API, Selenium, Postman), hosting with Docker, and every update going live by itself. Each is recorded in [FACULTY_SUGGESTIONS.md](FACULTY_SUGGESTIONS.md) and the testing map is [31-testing.md](31-testing.md).

| Ask | State on 2026-12-04 |
| --- | --- |
| Hosted with Docker | **Done.** One Docker image runs live on Render |
| Update goes live by itself | **Set up, not proven.** Render deploys the deploy branch after CI passes; the next merge will show whether it works |
| React and the latest framework | **Not started.** The pages are still plain HTML, CSS and JavaScript. React is goals P8 and P9 |
| PostgreSQL | **Done**, locally and live (Neon) |
| Unit, integration, API tests | **Exist** (424 in CI) |
| Selenium, Postman | **Not built** (goals T3, T2). Browser tests exist with Playwright |
| 50% of the work | **About 27% by goal count.** The ad itself (ad engine, verification, editor) is not built. What 50% means must be agreed with the faculty |

## The first update (what the faculty asked for)

| Requirement | State | Evidence |
| --- | --- | --- |
| Repository setup | Done | GitHub repo, short README, `docs/`, CI, templates, every change a merged pull request |
| Database setup | Done | 8 tables, migrations 0001 to 0004. PostgreSQL 19 is the default (since 2026-12-04), and CI runs everything on it (and on SQLite). The owner has not yet run the new default on their PC |
| User sign-up, sign-in and profile | Done | Pages, API and database, passed on the owner's PC (2026-11-22) and in GitHub Actions |
| Project management setup | **Half done** | 38 goals and 5 milestones on GitHub. Jira board and GitHub Projects board not created, teammates not added |

## Tests: who has run what

| What | GitHub Actions | Owner's PC | Not tested |
| --- | --- | --- | --- |
| Backend logic and API (366 tests) | Passes | Passed 2026-11-22 (before the admin work) | |
| Migrations 0001 to 0002 on PostgreSQL | | Passed 2026-11-22 | |
| Migrations 0003 and 0004 (admin) | Pass on SQLite and PostgreSQL in CI | Not run on the owner PC yet | PostgreSQL |
| Sign-up, sign-in, profile in a real browser | Passes | Passed 2026-11-22 | Phones, Safari, Firefox |
| Admin console and admin sign-in (API and browser) | Pass | **Not run yet** | |
| Gemini or Groq with a real key | | | **Never tried** |
| Hosted database (Supabase or Neon) | | | **Never tried** |
| Photo upload from a browser | API only | API only | Through a page (no page yet) |
| Bangla text on screen | Looked at in screenshots | | Read by a native speaker |

## What I asked you to do, and what happened

This is the record of every request to run something or decide something. "Pending" means I have not heard back.

| Date asked | What I asked | Result |
| --- | --- | --- |
| 2026-11-22 | Run the first update on your PC (database, API, pages, demo users) with the run guide | Done. Sign-up, sign-in and profile passed on your PC. Along the way: port 8080 clash (fixed, PR #62), `.env` URL fix, sign-in card jump (PR #63) |
| 2026-11-22 | Put the admin lines in `.env`, open the admin page | You asked how to reach the admin page and I added it to the guide. No result reported from the admin console itself. **Pending** |
| 2026-11-24 | Run `./scripts/check_my_machine.sh --postgres --browser` and send `my-test-report.txt` | **Pending** |
| 2026-11-24 | Decide the AI plan | Done: option B accepted (ADR 0007) |
| 2026-11-24 | Provide free Groq and Gemini keys | **Pending** (needed only for the real-key check, F8.1) |
| 2026-11-25 | Answer the five decisions in [27-production-plan.md](27-production-plan.md) section 9 | Decided 2026-11-26: keep the default branch as it is (no rename, no protection); use Docker for PostgreSQL. **Pending:** API host (Render free or paid), domain, Cloudflare Pages + Neon + R2, automatic deploy on every merge |
| 2026-11-26 | On your Ubuntu PC: `git pull`, `./apply-fix.sh --postgres`, `./start-adbanao.sh`, `make seed`, two `curl` checks, sign in as Karim, open the admin login. Send errors or say "works" | **Pending** |
| 2026-12-03 | Create the Neon, Cloudflare R2 and Render accounts | Neon and Render done. R2 asks for a payment method and the owner has no card, so photos are stored in the database instead. No domain: one address for page and API |
| 2026-12-04 | Deploy the Blueprint on Render with the Neon string | Done. Live at https://adbanao.onrender.com; owner confirmed the home page loads. **Pending:** `/health` and `/health/db`, a sign-up on the live site |
| Not yet asked | Jira and GitHub Projects boards, teammates as collaborators | Owner and project manager. Still not done |

## Next up, in order

| # | Goal | Why this one | Who can do it |
| --- | --- | --- | --- |
| 1 | Finish the first update | Create the Jira and GitHub boards and add teammates ([09-development-process.md](09-development-process.md)). The branch rename and protection were declined on 2026-11-26 | **A person** (owner) |
| 2 | Owner runs `./scripts/check_my_machine.sh --postgres --browser` and sends the report | Proves the admin work on a real PC | **A person** |
| 3 | Decide the production plan: [27-production-plan.md](27-production-plan.md) section 9 | The faculty asked for React, PostgreSQL and automatic deployment. Five decisions unblock everything | **A person** (owner) |
| 4 | P6 to P7 (F8, P3, P4 and P5 are done) | , first live deployment, automatic deployment | Claude writes; a person creates the hosting accounts |
| 5 | U1 (P8), P9, P10 | The React app replaces the old pages one by one; production hardening | Claude writes; a person judges the look and Bangla |
| 6 | A1 to A7 ad engine | The core of the product, now delivered live from day one | Claude writes and tests; a person judges how the ads look |
| 7 | V1 to V6 verification | The reason the product exists | Claude writes and tests; a person judges accuracy |
| 8 | S1, S4, S5 evaluation, security review, release | Ship | Mixed |

One goal at a time, each as a pull request with CI, then merge and pull.

## What Claude can do alone, and what needs a person

| Area | Claude alone | Needs a person |
| --- | --- | --- |
| Backend code, database changes, migrations | Write, test in CI, merge | Run it once on a real PC and PostgreSQL |
| Ad rendering (A1 to A7) | Code, unit tests, sample images | Look at the sample ads and say whether they look professional. Check Bangla fonts |
| Verification (V1 to V6) | Code, a test set with known good and bad ads, measurements | Judge the wording of messages, decide the false-alarm level you accept, approve the final rules |
| OCR (V2) | Code and a CI setup with Tesseract | Check how well it reads Bangla on real ad images |
| React app (U1, U4 to U10) | Write the code. GitHub can build and run browser tests. Claude's own sandbox cannot install packages, so it cannot run the app | Run it on your PC and phone, try it as a user, say what feels wrong |
| AI text (F6) | Code and fake-provider tests are done | **Get a free Gemini or Groq key**, put it in `.env`, try it, judge the writing quality |
| Hosted database | Config and docs | **Create the Supabase or Neon account**, give the connection string through `.env` only |
| GitHub and Jira | Open pull requests, issues, merge, close | **Create boards, add collaborators, rename and protect the branch, accept invitations** |
| Deployment (P4, P6, P7) | Dockerfiles, config, scripts, workflows | Create the hosting account, add secrets, own the domain |
| Security review (S4) | Check list, fixes, tests | Final sign-off. Rate limiting and password reset need decisions |
| Name and legal | | **Check the AdBanao name for trademark and domain** |
| Approvals | | Every approval is yours. A chat "approve" is a direction, not a review of the code |

## Human test list (things Claude cannot judge or reach)

- [ ] Run the machine check with PostgreSQL and the browser; send `my-test-report.txt`
- [ ] Walk through the admin console on your PC ([22-admin.md](22-admin.md), Try it): admin sign-in with the secret word, suspend and reactivate a user, CSV download opens in a spreadsheet
- [ ] Open the pages on a phone and in a second browser
- [ ] Ask a Bangla reader to read the pages and the admin page and mark wrong or unnatural text
- [ ] Put a real Gemini or Groq key in `.env`, call generate-copy, and judge the writing
- [ ] Try a hosted PostgreSQL (Supabase or Neon)
- [ ] Run the Adminer queries in [24-database-story.md](24-database-story.md) and report any that fail
- [ ] Read the wording of error and warning messages (price, photo, sign-in) as a user

## Blocked or waiting on a person

| Item | Waiting on |
| --- | --- |
| Jira board, GitHub Projects board | Owner and the project manager |
| Teammates as collaborators | Owner |
| Default branch rename and protection | Declined by the owner on 2026-11-26. The automatic deploy will run from `step-01-repo-setup` |
| Real AI key, hosted database | Owner |
| Trademark and domain check for AdBanao | Owner |

## Known gaps

No limit on wrong sign-in guesses. No password reset by email. The AI model names are settings now (F8) with new defaults, but they have never been tried with a real key (F8.1); some Gemini models were reported to stop answering before their announced date. Details and the goal that closes each one: "Known gaps" in [PROGRESS.md](PROGRESS.md).

## Activity log

Every merged step, in date order, with test results: the **History** table in [PROGRESS.md](PROGRESS.md). Update it and this page in the same pull request as the work.
