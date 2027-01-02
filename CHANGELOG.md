# Changelog

All notable changes are listed here. Format: [Keep a Changelog](https://keepachangelog.com),
versions follow [Semantic Versioning](https://semver.org).

## [Unreleased]

### Fixed (P7-04)
- The workflows for the nightly backup and the weekly list of disposable email domains were not valid YAML and could never start; every push showed them as failed.

### Security (P6-10)
- `make evaluate ARGS="--plans FILE"` reads only reports of earlier runs under `reports/evaluation/`, not any file of the computer.

### Added
- `run-adbanao.sh`: double-click it on Linux to run the app. It opens a terminal window, starts Docker when the database needs it, and opens the browser. `start-adbanao.sh` and `stop-adbanao.sh` also work with a Python folder named `venv`.

### Added (P6-04)
- Fix also repairs two more problems: it puts the product's new photo into an ad that shows the old one, and it draws an ad again when its finished picture is gone or shows another product. The result is a new version that has to be approved.

### Fixed (P6-04)
- Saving an ad whose picture was damaged in storage left the damaged file there when the new picture was the same; now it is replaced.

### Added (P6-12)
- "Ask an AI what it thinks" on the page of an ad: an AI looks at the finished picture and scores tone, focus, tidiness and how it suits the buyers, with a short reason in English and Bangla. It is advice and never stops or allows an approval. A small copy of the picture is sent to Cloudflare or Google Gemini, and only after the press; the privacy page says so.
- `POST /ads/{id}/versions/{version_no}/opinion`, the job kind `ad.opinion`, and `can_ask_ai` in the answer of a check (rule `ai_opinion`, `RULESET_VERSION` 9, migration 0070, ADR 0065).

### Added (P6-11)
- Suggested ads have clean shapes over their background: lanterns and a moon for Eid, flowers, garlands, candles, pencils, leaves or confetti for other occasions and looks. The app draws them in the ad's colours, out of the way of the product and the words. Ads from before stay as they are.

### Changed (P6-11)
- AI backgrounds are asked for light, texture, colour and blur only. One that shows an object, a person, a flag or writing is not used. The prompt no longer names the product. Pictures of the library from before are looked at again before ads get them (migration 0069, ADR 0064).

### Added (P6-10)
- `make evaluate` also checks and repairs the ads of the 50 briefs, as they are and with ten kinds of errors put in, and writes the blocking and repair rates. `--plans` uses the plans of an earlier run, `--jobs` works on several briefs at once, and `--raters` writes pictures and sheets for people who rate the ads blind.

### Added (P6-09)
- On the Bangla pages, refusals, problems of a form, check results with their advice, and the site's own notifications are in Bangla. What a newer server says and the page does not know yet is shown in English.
- Answers of the API carry `words` (`code` and `values`) next to each sentence: in errors, form problems, job errors, photo remarks, readiness issues, notifications and the answer of a forgotten password. `python -m app.cli messages` lists all sentences (migration 0068, ADR 0063).

### Changed (P6-09)
- A picture of an unknown kind is refused with "This kind of image is not supported" instead of "This images are not supported".

### Fixed (P6-08)
- A tap that comes while a page change is still animated is no longer lost: the animation ends and the button under the finger is pressed.

### Added (P6-08)
- The check opens the finished picture and compares the product in it with your photo. A product that looks different, or a picture that is gone, stops the approval (rule `product_pixels`, `RULESET_VERSION` 8, migration 0067).

### Added (P6-07)
- The checks on the page of an ad are grouped by category and say what stops the approval (red), what is advice (amber) and what passed (green). When only advice is left the page says so.
- "Fix" and "Fix all" repair what the server can repair. The ad gets a new version, which is checked at once and has to be approved.
- Each check result says whether it stops the approval (`blocking`) and whether a repair can be tried (`fixable`).

### Added (P6-05)
- "Read the words in the picture" on the page of an ad: the browser reads the finished picture and the server compares that with the ad's words. It runs on the person's device, loads a few MB the first time, and is advice: it never stops or allows an approval.
- `GET /ads/{id}/words`, `POST /ads/{id}/versions/{version_no}/findings`, and `direct=true` for the picture of a version.

### Added (P6-04)
- `POST /ads/{id}/fix` repairs what the check finds: the price, unit, brand, contact and logo of today, the real discount, other words for an unsupported claim, readable colours, and words that lie on the product or too close to the edge. The repaired ad is a new version, checked and not approved.

### Added (P6-03)
- The check finds a discount in the words that does not fit the two prices (by more than one point), and an offer whose last day is over. Both stop the approval.
- It advises when the ad lacks the brand's logo of today, or the stored logo is not the uploaded file.
- Claims in Bangla ("সেরা", "গ্যারান্টি", ...) that the product details do not support are found in every ad, as the English ones are. A "sweet treat" is no health claim any more.

### Added (P6-02)
- The check now looks at the drawn ad: contrast, size of the letters, busy background, words on the product, the parts a platform covers, and how much of the picture is words. Words with too little contrast stop the approval; the other five are advice.
- A refused approval names the rules that stop it (`details.rules`).

### Changed (P6-01)
- Each check of an ad is a rule of its own, and the table `check_rules` decides how serious a problem is and whether it stops the approval. What the checks decide is the same as before.
- A check result names its rule and has a code and values next to the English sentence (`rule`, `code`, `values`), so that pages can say it in Bangla (P6-09).

### Security (P5-19)
- The browser now refuses styles written into a page, as it already did for scripts. Only the one style block of the app's own page is allowed, by its fingerprint. Nothing looks different.

### Changed (P5-18)
- A product photo with a short side under 320 pixels is refused, because no ad can look right with it. From 320 to 599 pixels it is accepted, with a remark that it may look blurry.
- Both messages say what to do, in English and Bangla: send the original photo, not a screenshot. The create page shows them under the photo, and what you typed stays.

### Fixed (P5-17)
- A text you added to an ad and then hid is no longer lost: it is still there after a reload and can be shown again.
- Rude words are refused in added texts too, as in the headline.

### Added (P5-16)
- "Remove background" works: the browser finds the product, you look at the result, and Keep puts it on the ad. The first time it downloads about 8 MB. The original photo stays, and every ad can go
  back to it. Every point of the picture comes from your own photo.
- Suggested ads use the photo without its background when you kept one.

### Changed (P5-16)
- The web app is built with background removal on; `VITE_FEATURE_CUTOUT=false` switches it off.

### Added (P5-15)
- Three suggested ads for a brief, each with its reasons for the layout, colours, letters and background. Pick one and it becomes a draft ad, exactly as shown. The others go after 24 hours.
- The badge and the contact of such an ad can be moved, coloured and hidden in the editor.

### Changed (P5-15)
- The check of an ad also reads the badge and the contact, and knows the offer of its brief.

### Added (P5-14)
- The server paints backgrounds for planned ads at night with what is left of Cloudflare's free allowance: six for every look and every occasion. Pictures with writing, in the wrong colours or
  like one that is there are not kept. `AI_LIBRARY_FILL=false` switches it off.

### Fixed (P5-14)
- The painter is asked for crimson instead of pink when an ad has a deep red.

### Added (P5-13)
- Planned ads get a background: a ready picture that fits their colours and style, one painted by an AI, or one the app draws in the ad's colours. A painted picture with writing in it is not used.
  No page uses it yet.

### Added (P5-12)
- Post text for Instagram, next to Facebook, WhatsApp and Reels. Every text fits its platform, and the editor shows how long it is.

### Changed (P5-12)
- Hashtags come only from the product, the brand and short features, no longer general ones such as #ShopNow. The post promises no delivery when the seller wrote none.
- Bangla ads show the price in Bangla digits on the picture, as in the editor and the post text: ৳১,০০০.

### Fixed (P5-12)
- The price in the post text is written as on the ad: ৳1,000, not ৳1000. Bangla hashtags keep their vowel signs.

### Added (P5-11)
- Ads can be drawn in the eight arrangements of the playbook, in every size, with the colours and fonts of a plan, a badge and the seller's contact. A soft patch keeps words readable on a picture, a product with a clear background stands whole on the ad, and products get a shadow. No page makes such ads yet; ads made today look as before.

### Fixed (P5-11)
- A word that is wider than its place on the ad, such as a long web address, gets smaller and then goes on in the next line. It ran over the edge.

### Added (P5-10)
- The app can plan three ads for a brief: texts in English and Bangla, layout, colours, fonts, background and the reasons, all from the product's facts, the brand and the playbook. Without an AI, plain rules plan them. No page shows the plans yet. They are part of the backup.

### Added (P5-09)
- `make evaluate` sends 50 briefs, in English and Bangla, through the steps that make an ad and writes how many AI replies were valid and how long it took.

### Fixed (P5-09)
- Filling in a brief from the seller's words without an AI no longer takes a percentage ("15% lower", "১৫ ভাগ কমে") for a price.

### Changed (P5-08)
- The daily budgets of the AI services are counted in the database: a restart no longer resets them, and they hold for several copies of the app together.

### Added (P5-07)
- A page for briefs: what an ad for a product should do, and for whom. Product, price and goal are enough. Ads do not follow a brief yet.
- The form can be filled in from the seller's own words. Every value that was understood is shown for checking, and at most two questions are asked.
- Own audiences: age, gender focus, place, language, reading level, spending and interests. Audiences and briefs are part of the backup.

### Added (P5-06)
- A brand has a profile: what it stands for, up to three traits, how its ads should look, a font pair, words to use and to avoid, WhatsApp number, page name and delivery area. It is part of the backup. Ads do not follow the look and the words yet.
- The brand form can take up to five colours from the logo.

### Added (P5-01)
- At start-up the log says whether each AI service still offers the configured models; a missing one is a warning. `AI_MODEL_CHECK=false` turns it off.

### Changed (P4-12)
- The app is served at `/` instead of `/next/`. Links to the old addresses, also emailed ones, lead to the new ones. The addresses of the first pages (`/profile.html`, `/admin.html`, ...) are gone.

### Removed (P4-12)
- The second hero at `/next/hero-preview` and the copy of the first home page.
- The last code of the first version. The profile, create, Terms and Privacy pages now use the same top bar, colours and fonts as every other page.
- Google Fonts: the app serves its own fonts, and the content policy no longer allows Google.

### Added (P4-10)
- Every page of the admin console has its own address (`/next/admin/users`, `/next/admin/users/<id>`, `/next/admin/activity`, ...), and its filters are part of it. Each chart can be shown as a table.
- `GET /admin/session` says whether this session may use the admin console.

### Changed (P4-10)
- The admin console is rebuilt in the look of the new pages. Someone who is not signed in as an admin with the secret word gets the admin sign-in page; before, a signed-in seller saw an "Admins only" page.
- Lists of the console show a fixed number of rows per page, with buttons for the page before and after.

### Added (P4-09)
- A page for each ad (`/next/ads/<id>`): check results, Approve, Download, Share with the post text, and the history with a way back to an earlier version.
- `GET /ads` takes `status`; `GET /ads/{id}/versions/{version_no}/image` gives the picture of a version.

### Changed (P4-09)
- The dashboard shows the saved ads with filters by status and product, page by page. Its lists of products and brands are gone, because they have pages of their own; so are the number tiles and the search box.

### Added (P4-08)
- Pages for brands and products (`/next/brands`, `/next/products`), in English and Bangla: add, change, archive and restore, with logo, colours and photo. The dashboard links to them.

### Fixed (P4-08)
- Side panels showed a second scrollbar.

### Changed (P4-07)
- The editor can take back 50 steps (before: 10), also with Ctrl or Cmd and Z, and forward with Y. Holding an arrow key is one step.
- Shift with an arrow key moves a piece by 10% of the ad (before: 5%). The photo can be moved with the arrow keys too.
- Delete hides a piece, also a text that was added; its Show button gives it back. The ✕ in the list still removes an added text.
- Changes are saved 1.5 s after the last one (before: 0.9 s), so fewer versions are made, and also when the page is left.

### Fixed (P4-07)
- Escape while typing on the ad gives back the old words on the server too, when the typed ones were already saved.
- A drag that the phone interrupts puts the piece back; before, the piece stayed there without being saved.
- A slight tremble of the finger is a tap, not a drag.

### Changed (P4-06)
- The ad on the Create page is now the server's own picture, the one that is downloaded, drawn again 300 ms after each change. Before, the browser drew a look-alike with other line breaks.
- Moving a piece moves its outline; the picture follows when it is drawn.

### Added (P4-06)
- `GET /render/spec`, `GET /render/background` and `POST /render/preview`.
- A notice that Bangla letters cannot be drawn in the picture yet. They always came out as empty boxes in the file; the page now shows it too.

### Changed (P4-05)
- The home page has the new design system: DM Sans and Noto Sans Bengali, larger touch targets, and full use by keyboard. Its layout, artwork and motion stay.
- The footer says that what you make is saved in your account (before: that nothing is saved), and links to the Terms and the Privacy notice.

### Fixed (P4-05)
- Links to a section of the home page (`/next/#features`) from other pages lead to that section.
- On phones the account buttons no longer cover the logo.
- The short messages of the Create and Admin pages (such as "saved" or "failed") can be seen again; a style of the old home page hid them.

### Added (P4-04)
- Sign in, sign up and confirming an email address have pages of their own (`/next/signin`, `/next/signup`, `/next/verify-email`). Older links to them still work.
- When a session ends, the app says so, asks to sign in and returns to the same page.

### Changed (P4-04)
- After signing in or up, the dashboard opens, or the page the person wanted (before: the home page).
- The forgot, reset and admin sign-in pages have the new design, in light and dark.

### Added (P4-03)
- The design system for the new pages: colours for light and dark, type sizes, and buttons, form fields, dialogs, messages, tabs and loading, empty and error states, checked for accessibility.
- DM Sans and Noto Sans Bengali are served by the app itself. The present pages look the same as before.

### Added (P4-02)
- The web app has a typed API client, generated from the reviewed OpenAPI document; a test fails when it is out of date.

### Added (P4-01)
- A page that fails shows a plain message in English or Bangla, with a way to load it again and the request id, instead of technical text.
- ESLint checks the new web folders (`app`, `features`, `shared`), including which folder may import which.

### Changed (P3-18)
- Signing up, changing a password and resetting it refuse the 10,000 most common passwords. Existing passwords keep working.

### Fixed (P2-15)
- Uploading a profile photo, downloading or restoring a backup and deleting an account no longer hold a database connection while pictures are read, stored or deleted.

### Changed (P2-14)
- **Breaking for direct API callers:** every error body is now `{"error": {"code", "message", "details", "request_id"}}`.
- **Breaking for direct API callers:** the lists of brands, products, ads and sent messages answer `{"items", "next_cursor"}` and take `cursor` instead of `offset`; notifications and reports have pages too. Admin Users and Activity keep numbered pages.
- The web app loads every brand, product and ad, not only the first 200.
- A request without the CSRF token answers code `csrf_failed` (was `csrf_token`).

### Added (P2-14)
- `tests/contract/openapi.json`, the reviewed API contract, checked by a test and updated with `make openapi`.

### Fixed (P2-14)
- A NUL character in a text field answered 500 on PostgreSQL; it is refused with 422 on every route now.
- Numbers from the product's facts next to each other ("285 320 500") were reported as an invented phone number.

### Added (P2-13)
- `GET /health/ready` says whether the database and the file storage answer (503 names the part that is down).
- The access log line shows duration and user id, and with `LOG_JSON=true` also the route.
- Optional error reports to Sentry (`SENTRY_DSN`), without personal data.

### Fixed (P2-13)
- The log line of an unexpected error carries the request id; database errors no longer log the values of the statement; the container no longer logs query strings, which could hold a password-reset token.

### Added (December 2026, P4-12)
- **Notifications:** a bell with unread count in every signed-in top bar (also on the home page), an icon per notice, a two-line preview and a full-message overlay. Admins can send an announcement (up to 5000 characters) to one user or everyone. New table `notifications` (migration `0012`), routes `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`, `POST /admin/notifications`, `GET /admin/notifications/sent`. See `docs/features/notifications.md`.
- **Report a problem:** a green flag button at the bottom right of the ad maker; admins read and answer in a new Reports page and the answer reaches the person's bell. New table `issue_reports` (migration `0013`), `POST /reports`, `GET /admin/reports`, `POST /admin/reports/{id}/resolve`. See `docs/features/report-a-problem.md`.
- **Your data and account (Profile):** export a backup ZIP (`GET /users/me/export`), import it again (`POST /users/me/import`, adds work, ads come back as drafts), and delete your own account (`POST /users/me/delete`, password required). See `docs/features/account-data.md`.
- **Forgot and reset password** pages redesigned, with a styled HTML email sent through the same mail route as the sign-up code. See `docs/features/password-reset.md`.
- **Admin console split into pages** (Dashboard, Users, Activity, Analytics, Notifications, Reports). See `docs/features/admin-pages.md`.
- **Terms of use and Privacy notice in Bangla**, with a language switch in the top bar.
- **Smoother navigation:** direction-aware page transitions, placeholder cards while lists load, parallel loading on the Dashboard, and a scheduled `keep-warm` workflow that pings the free server every 10 minutes. See `docs/features/page-transitions.md`.
- `docs/11-technologies.md`: every tool and library, its purpose and the decision behind it. Recorded test results in `docs/08-testing.md`.

### Changed
- **Old page copies and pixel checks removed.** The `/next/legacy/*` copies, the `react-parity` and `visual-match` CI checks, and their scripts are deleted, because every page is now React and accepted. Pull requests no longer wait about 25 minutes for the pixel comparison. 
- **Old `frontend/` folder deleted.** The API no longer serves old pages, the looser security policy for them is gone (every page now gets the strict one), and the local start script runs the API on port 8000 which serves the built app (Node.js builds it once). The six photos the pages use moved to `web/public/img`. Old bookmarks still redirect to the React pages.
- The database moved from Neon to Supabase (free, Singapore). Production is on migration `0013`.
- The nightly OWASP ZAP scan runs again (it could not start its container); three ZAP findings (SRI on Google Fonts, CSP style-src) and the Pillow `ImageMath` advisory are accepted in `docs/testing/security.md` with an expiry date and an approver.

### Changed
- **Sign-up now waits for the emailed code.** With email set up, "Create account" makes no account: it emails a 6-digit code (10 minutes, 5 tries, one resend a minute, five a day) and the sign-up screen asks for it. The account is created, already confirmed, and signed in only when the right code is typed. Without email set up (local development) sign-up still creates the account at once. New routes: `POST /auth/signup/verify` and `POST /auth/signup/resend`; `POST /auth/signup` answers 202 instead of 201 when a code is needed.
- **Free mail without a paid or third-party sender:** codes can be sent from your own Gmail through a small Google Apps Script (`GMAIL_SCRIPT_URL`, `GMAIL_SCRIPT_SECRET`, setup in `docs/mail/gmail-apps-script.md`), or by plain SMTP (`SMTP_USERNAME`, `SMTP_PASSWORD`; Gmail app password). Render's free plan blocks SMTP ports 25, 465 and 587, so on Render the Apps Script is the way. Mailjet and Brevo stay as optional fallbacks, tried in turn if the way before fails.
- **Database migration `0010`** adds the `pending_signups` table (it only adds a table; `users` is untouched). Accounts made before this keep working: if they were never confirmed they still see the "Confirm your email" box after signing in.

### Fixed
- CI after the quality-gates merge (#149): the React dashboard, admin sign-in and admin console carry the `data-testid` hooks the Selenium tests use again, and the dashboard shows "Email confirmed" after the emailed code, as the old page did. The golden ad pictures are redrawn from the test's own fixture photo, Prettier skips the frozen copies in `web/src/legacy/*.html`, the React parity job installs Playwright, and `docs/testing/` is no longer git-ignored so the catalogue the checks read can be committed.

### Security
- Security headers on every response and CSRF protection (P2-12): a Content-Security-Policy with `frame-ancestors 'none'`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy` and HSTS in production. Requests that change data while signed in must send the `csrf_token` cookie back as `X-CSRF-Token` (the web app and the Postman collection do), and a change whose `Origin` is another site is refused. Anyone calling the API with a script and the session cookie must now send that header. The ZAP exceptions for missing CSP and anti-clickjacking headers (10038, 10020) can be removed. The old pages and the old copies under `/next/legacy` keep a looser script policy (inline scripts allowed) until they are deleted in P4-12. The check scripts in `scripts/` (smoke, admin, seed, image check, big photo, AI smoke, Create page) send the token through `scripts/csrf_client.py`.
- The local admin login is no longer written in the repository. It is made randomly on first start, saved in the git-ignored `.env`, and `setup_admin.py` refuses to run when `APP_ENV=production`. The old published admin account is switched off on machines that used it. Change that password anywhere it was reused.

### Changed
- **PostgreSQL 19** (released 2026-11-19, the current version) is now used in CI, Docker Compose and the docs, instead of 16. **Local data note:** the Compose volume is renamed (`pg19data`) because PostgreSQL 19 cannot open the old 16 files. After `git pull`, run `docker compose down`, then `./start-adbanao.sh` and `make seed`; your old local demo data is not carried over (remove the old volume with `docker volume ls` then `docker volume rm <name>_dbdata` if you want the space back).
- **Breaking for old pages and scripts:** the API now lives under `/api/v1` (`/api/v1/auth/login`, `/api/v1/brands`, ...). `/health` and `/health/db` stay at the root. The pages and scripts were updated; reload any open page. Old addresses answer 404.
- `start-adbanao` and `stop-adbanao` now only stop AdBanao's own servers on ports 8000 and 5173. If another program uses a port, they say which one and leave it running instead of killing it. They ask it to stop politely first.
- PostgreSQL in Docker is now the default database for a new setup (`.env.example`, `apply-fix`, the start scripts, the settings default). The start script starts the container, waits for it and explains Docker problems. SQLite remains an optional quick start: `./apply-fix.sh --sqlite`. To switch an existing SQLite setup: `./apply-fix.sh --postgres`, then `make seed`. Goal P3 done.

### Added
- `FOR_TEAM_MEMBER.md` in the root: install, exact code, run, test, feature branches, deploy and a table of all tools, in simple steps for Linux and Windows. 24 ready-made `feature/*` branches, one per ad-generation, verification, screen and testing goal.
- `docs/33-ad-tools.md`: the free image, editing and AI tools from the owner's notes, with the licence of each checked. Not safe for a free public product: IMG.LY background removal (AGPL), RMBG 2.0 and FLUX.1 dev (non-commercial), SVG Backgrounds (paid extended licence for templates), GitHub Pages (forbids commercial services). Chosen: Konva editor, Pillow renderer, BiRefNet-lite (MIT) for optional background removal.
- New React app in `web/` (React 19.3, TypeScript 7, Vite 8, Tailwind CSS 4, TanStack Router and Query, i18next English/Bangla, Vitest). Only the home page is moved so far; it is served at `/next/` next to the old pages, which stay at `/`. The Docker image builds it in a Node 26 stage, and CI has a new `web` job (lint, type check, 16 tests, build). Versions and reasons: `docs/32-tech-stack.md`.
- One address online: the API now serves the pages (`frontend/`) at `/`, the Docker image contains them (build with `docker build -f backend/Dockerfile .` from the repository root), and the pages call their own address unless opened on the development port 5173. `render.yaml` describes the free Render service. `docs/30-first-deployment.md` has the steps. CI repeats the browser sign-up test through the single address.
- Photos can be kept in the database (`STORAGE_BACKEND=database`, new table `stored_files`, migration 0005), so the live site needs no bucket account or card. CI uploads a logo to the running container and checks the row.
- Goal P5: photos are stored through `app/storage` (local folder or S3-compatible bucket such as Cloudflare R2; `STORAGE_BACKEND`, `S3_*`). The database stores the same key either way. Online the API refuses to start without a bucket. CI tests the S3 code against a moto fake S3 server.
- Goal P4: the API has a Dockerfile (non-root, health check, migrations at start), exact hash-pinned packages (`requirements.in` compiled to `requirements.txt` by the CI job `lock`), `COOKIE_DOMAIN`, and refuses unsafe production settings. CI job `docker-image` runs the image. See `docs/29-deploying-the-api.md`. Install now uses `pip install --require-hashes -r backend/requirements-dev.txt`.
- API foundations (F8): every answer has an `X-Request-ID`; every error has `detail`, `code` and `request_id` (existing pages keep working); one log line per event with the request id, JSON with `LOG_JSON=true`; AI model names are settings (`GEMINI_MODEL`, now `gemini-3.5-flash-lite`, and `GROQ_MODEL`); `GET /health/providers`. See `docs/28-api-conventions.md`.
- CI job `start-script` now runs twice: PostgreSQL in Docker and SQLite.
- CI runs the whole test suite and every migration on PostgreSQL 16 as well as SQLite, and the end-to-end job runs the real API on PostgreSQL. `make test-pg` does the same on the Docker database. First step of goal P3.
- CI job `start-script` runs `apply-fix.sh`, `start-adbanao.sh` and `stop-adbanao.sh` on a fresh SQLite database: API and pages start, the admin is made and can sign in, stop frees the ports, and another program on a port is left running. Also runnable by hand: `scripts/check_start_scripts.sh` (it replaces `.env`).

### Docs
- Production plan: `docs/27-production-plan.md` (React, PostgreSQL and automatic deployment, as the faculty asked), new roadmap milestone M5 (P1 to P11), ADR 0008 (proposed). The old goals S2 and S3 became P4, P6 and P7.
- The faculty demo, the PC test guide and the README now say SQLite is the default and PostgreSQL is optional. The demo has two setups (SQLite, PostgreSQL) and uses the admin login from `.env`.

### Removed
- Leftover `*.bak` backup files, the duplicate `files/` folder and `apply.sh` (nothing used them). `*.bak` is now git-ignored.

### Fixed
- The Bangla headline on the home page is smaller so it no longer overflows or shifts the hero layout.
- The home page nav bar stays at the top while scrolling.
- The home page footer no longer says nothing is saved (accounts are real; only the ad creation page is a prototype).
- Sign-in and sign-up card no longer changes layout when an error message appears: space for the message is reserved. A network failure now shows the short translated message.
- The database viewer port can be changed with `ADMINER_PORT` when 8080 is already in use.

### Added
- "How to start" guide on the ad creation page, with a "Don't show this again" option and a "How to start" button to open it again.
- The run guide now lives in `docs/26-run-adbanao.md` (moved from the project root).
- ADR 0007: the AI proposes the design, our code renders and checks it.
- AI and ad engine plan (`docs/25-ai-and-ad-engine-plan.md`).
- Project tracker (`docs/TRACKER.md`) and `scripts/update_tracker.py`.
- Project documents, backend skeleton and database models.
- Product and brand profiles: input, price and unit cleanup, photo validation, readiness report.
- Grounded product description and ad text generation with fact checking and basic-text fallback.
- Documentation set in `docs/` (17 topic files and an index), decision records, CI workflow, Makefile and developer tooling.

### Added
- User accounts: sign up, sign in, sign out, profile read and update, password change (`/auth/*`, `/users/me`).
- Alembic migrations with an initial schema (`make migrate`).

### Added
- Admin sign-in page with email, password and secret word (migration 0004), `make admin-secret`, gradients on the sign-in and sign-up page.
- Admin console: user roles, account suspension, activity log (migration 0003), `/admin/*` API, CSV downloads, `frontend/admin.html` (light/dark, desktop/phone, English/Bangla), `make admin`, demo admin user, admin end-to-end checks.

### Fixed
- Type error in price validation message (mypy).

### Changed
- README shortened for readers. All other documentation moved into `docs/`.
- Code moved into `core`, `db`, `domain`, `providers`, `api/v1` and `schemas`. Tests moved to `backend/tests`.
