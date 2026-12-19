# Faculty suggestions

Every suggestion from faculty is recorded here, with the decision and where it went in the plan.

## Applied so far

| Date | Suggestion | What changed | Where |
| --- | --- | --- | --- |
| 2026-11-16 | Make the product **image-ad based**: the ad is an image generated from the user's details, product information and photo | Renderer built on layers (Pillow). Photo is placed untouched | Goals A1 to A7 |
| 2026-11-16 | The interface must be **user friendly** | Four guided screens, plain-language results, draft saving, Bangla option | Goals U1 to U9 |
| 2026-11-16 | The user enters everything once, and the system also writes the **product description** | `key_features` field and text generation from the same facts | F4 (done) |
| 2026-11-16 | After the ad is made the user can **modify it on top of that ad** | Ad stored as editable layers with versions and undo. Every edit is re-checked | A5 to A7, U6 |

## New suggestions (to fill in)

Add every new suggestion here before work on it starts. Each one gets a goal ID in the [roadmap](07-roadmap.md) or a decision to decline with a reason.

| Date | Suggestion | Raised by | Decision (accept, change, decline) | Goal ID | Notes |
| --- | --- | --- | --- | --- | --- |
| 2026-11-25 | "Use a production ready framework like React and PostgreSQL, not SQL or JavaScript, and deploy it early so when I do new work it is updated in production too" | Owner (from faculty) | Accept | P1 to P11 | PostgreSQL is the default and live (done, P3). Docker deployment is live (P4, P6). **React with TypeScript is not started**: it is goals P8 (U1) and P9, after the first live deployment. Plan: [27-production-plan.md](27-production-plan.md) |
| 2026-12-04 | "Get 50% of the work done by 17 December" | Owner (from faculty) | Accept | M6 | Date: 17 Dec 2026. Open question for the faculty: 50% of which list (the 46 goals, or the first version of the product)? Today about 27% by goal count, and the ad itself is not built yet. Plan and options in [TRACKER.md](TRACKER.md) |
| 2026-12-04 | "If I ask, show the testing: unit testing, integration testing (optional), API testing, Selenium testing, Postman" | Owner (from faculty) | Accept | T1 to T4 | Unit, integration and API tests exist (424 in CI) and browser tests exist, but with Playwright, not Selenium. Postman and Selenium are new goals. Map: [31-testing.md](31-testing.md) |
| 2026-12-04 | "Host the app using Docker" | Owner (from faculty) | Accept | P4, P6 | Done: one Docker image, running live on Render (free) at https://adbanao.onrender.com |
| 2026-12-04 | "When you update anything it should directly get updated to the live one" | Owner (from faculty) | Accept | P7 | Configured, not yet proven by a real merge. Render deploys the deploy branch after CI passes |
| 2026-12-17 | (Update 2 review) The application should be **connected to someone's Facebook page, group or account**, so a business can make **several posts of an ad** and use our system as a **bot to post** on their page or group | Faculty, shown at Update 2 | Accept (plan first) | TBD (new goal, to be numbered in the task ledger) | Not started. Ideas to settle before building: (1) the owner signs in with Facebook and picks a Page; we keep only a revoked-on-request token; (2) "Post this ad" and "Schedule" buttons on the saved ad, with the post text we already write for Facebook; (3) several posts or times per ad, with a log of what was posted; (4) groups: Meta limits what apps may do in groups, so check the current Graph API rules first. Needs a Meta developer app, the page posting permission and Meta app review. Free tier only, no paid service. Never post without the owner pressing the button or setting a schedule themselves |
| | | | | | |

## Process

1. Add the suggestion to the table above on the day it is given, in the raw words used.
2. We decide: accept, change or decline, with a reason.
3. An accepted suggestion gets a goal ID in the [roadmap](07-roadmap.md), or changes an existing goal.
4. The change is recorded in `PROGRESS.md` history and in the changelog.
5. Nothing is silently dropped. A declined suggestion keeps its reason in the table.
