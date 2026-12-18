# AdBanao: full progress report and hand-over guide

Updated **18 Dec 2026** (Project Update 2 was on **17 Dec 2026**). Live site: https://adbanao.onrender.com. Repository: `Shimu-I/ad-banao`, working and deploy branch `step-01-repo-setup`. Owner: Jasmin Sultana Shimu, United International University.

This report is written so that someone who has never seen the project can read it top to bottom, understand what exists, what was tried, what worked and what did not, and carry on. Section 1 explains the product. Sections 2 to 7 are the technical detail, tool by tool. Sections 8 to 11 give the status tables, what is untested, and the plan.

How to read the percentages: they are an honest estimate, not a measurement. **Built** means the code exists and the 10 automatic checks pass. **Verified live** means a person tried it on the live site. Several things are built but not yet verified live; they are marked.

---

## 1. What AdBanao is

AdBanao turns one product photo plus a few facts (name, price, short details) into a finished social-media ad picture, the words for it, and a ready-to-paste post text for Facebook, WhatsApp, Facebook Reels and Instagram Reels. It is aimed at small sellers in Bangladesh, so English and Bangla are both supported on the pages.

The central promise is **a verified ad**: the AI may write words, but it never touches the product photo or the price, and every edit cancels approval so the checks run again.

**Rules the project follows (set by the owner):**
- Free tiers only. No paid APIs, no credit card.
- Keys and passwords live only in Render's Environment settings. Never in git, never pasted into chat.
- One small pull request at a time; every change goes live only after all CI checks pass.
- Faculty asks (recorded in `docs/FACULTY_SUGGESTIONS.md`): image-ad based product; user friendly; user enters everything once and the system writes the description; the ad stays editable after generation; React + PostgreSQL; deploy early and auto-update live; show unit, API, Selenium and Postman testing on request; about 50% done by 17 Dec.

### The user flow
1. Sign up / sign in. 2. Create a brand (name, one logo) and a product (photo, name, price, details). 3. On the **Create page** the server draws the ad in the chosen size (square post, story, banner, and so on), AI writes the headline, tagline, description and button words. 4. The user edits directly on the ad (double-click to type, drag corners to resize, move the photo, pick colours, pick or paint a background). 5. Post texts for four platforms are built and can be edited. 6. Download PNG. (Verification results and Approve are not yet on screen; see section 9.)

### Architecture in one picture
```
Browser (legacy pages + React shell)
   |  JSON over HTTPS (/api/v1)
FastAPI backend (Render free Docker, 512 MB RAM)
   |-- Pillow renderer  -> ad PNG/JPEG
   |-- LLM providers    -> Groq / Gemini (ad words)
   |-- Mail providers   -> Mailjet / Brevo web APIs (email, currently OFF)
   |-- Cloudflare AI    -> FLUX background (optional, needs 2 keys)
   |-- Storage          -> photos/ads kept in the database (STORAGE_BACKEND=database)
Neon free PostgreSQL (SQLAlchemy + Alembic migrations 0001-0008)
```

---

## 2. Platform and tooling (what everything runs on)

| Part | Tool | Why / notes |
|---|---|---|
| Source and CI | GitHub, GitHub Actions | 10 checks on every change: Docker image build, start script on SQLite and on Postgres, tests on SQLite and on Postgres, web build and tests, end-to-end, dependency lock check, page screenshots, home-page pixel match (`visual-match`) |
| Hosting | **Render** free web service, Docker (`render.yaml`, `backend/Dockerfile`, Singapore) | `autoDeployTrigger: checksPass`: a merge deploys only after checks pass (about 5 min checks + 1 min build). Free service sleeps after 15 min idle and takes about a minute to wake. 512 MB RAM is the tightest limit in the project |
| Database | **Neon** free PostgreSQL | Locally SQLite is used for quick tests |
| Backend | Python, **FastAPI**, **SQLAlchemy**, **Alembic**, **Pydantic v2** + pydantic-settings, **httpx** | Dependencies pinned with hashes (`backend/requirements.in` compiled to `requirements.txt`; CI has a "lock" check) |
| Image drawing | **Pillow** (+ bundled DM Sans fonts) | Server-side renderer, section 3 |
| Frontend (legacy pages) | TypeScript/HTML/CSS in `web/src/legacy/pages/` (`// @ts-nocheck`, one big `run()` per page) | Create, profile, dashboard, sign-in, admin pages still live here; the old `frontend/` HTML folder still exists only because the `visual-match` check compares against it |
| Frontend (new shell) | React 19, Vite 8, TanStack Router (base path `/next`), Tailwind 4, i18next, lucide-react, vitest + jsdom | Only the home page is fully moved to React so far |
| Tests | pytest (531 backend tests, 92% coverage run locally), vitest (65), Playwright and Selenium (browser tests), Postman collection run by Newman | All of them except the coverage run are in CI; see section 7 |

**Environment variables (set in Render, never in git):** `DATABASE_URL`, `FRONTEND_ORIGIN`, `STORAGE_BACKEND=database`, `GEMINI_API_KEY`, `GROQ_API_KEY`, optional `MAILJET_API_KEY`, `MAILJET_SECRET_KEY`, `BREVO_API_KEY`, `MAIL_FROM_EMAIL`, optional `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` (model and daily limit have defaults in `backend/app/core/config.py`).

**Working on it (how a change is made):** branch from `origin/step-01-repo-setup` → commit → open a PR → wait for the 10 checks → squash-merge → Render deploys itself. Do **not** run `ruff format` over whole folders (it touches about 28 unrelated files); run `ruff check` and only format the files you changed. Home-page CSS changes must be mirrored into `frontend/index.html` or `visual-match` fails.

---

## 3. Ad generation, tool by tool

### 3.1 The picture renderer: Pillow (`backend/app/rendering/`)
- **Files:** `scene.py` (scene structure), `layout.py` (parses the user's layout edits), `render.py` (draws), `backgrounds.py` plus `backgrounds/` (4 watercolour pictures), `fonts/` (DM Sans bundled so exported ads look the same everywhere).
- **What it does:** takes the product photo, name, price, logo, background and per-piece layout, and draws a square post, story or banner with a headline, tagline, price badge and button. Five colour templates. Photo is placed untouched (position and zoom via focus point), never altered by AI.
- **Scene JSON:** every ad is saved with its `scene` (copy source, layout in percent units per piece: x, y, w, h, font size, colour, fill, hidden; photo focus x/y and zoom; panel; background colour; extras; post texts; logo key; photo key; background key). The picture can always be rebuilt from this, so editing never depends on a flattened image. Editing cancels approval; changing the size clears the layout.
- **What worked:** all of it, covered by about 27 render tests (photo focus, colours for badge/button/whole ad, large JPEG handling).
- **What did not work, and the fix (12 Dec):** the live site returned **502 Bad Gateway**. Render's events showed `server_failed … oomKilled memoryLimit 512Mi`. Cause: every edit re-rendered the full-resolution photo (a 16-megapixel JPEG took about 7 to 9 seconds and lots of memory), and two renders could overlap. Fix (PR #130): decode JPEGs at reduced size with `Image.draft()`, resize with `reducing_gap=3.0` (cover step 7 s → 0.14 s), and a `threading.Lock` so only one picture is drawn at a time. **Not yet confirmed live after the deploy.**
- **Not done:** Bangla text on the picture (Pillow needs the Raqm shaping library and a Bangla font; not checked).

### 3.2 The ad words (AI): Groq and Gemini (`backend/app/providers/llm.py`, `domain/generation.py`, `domain/grounding.py`)
- **Tools:** Groq chat API (`llama-3.3-70b-versatile`, JSON mode) and Google Gemini (`gemini-3.5-flash-lite`), called with plain `httpx`; no vendor SDK. Providers are tried in order from whichever keys exist (`providers_from_settings`).
- **What the AI writes:** headline, tagline, description, button text. It is "grounded": `grounding.py` checks that the words do not invent facts or change prices. If no key works or the AI fails, a **basic-text fallback** is used and the page says so ("The words were written by AI" vs "AI did not answer…").
- **Decision (ADR 0007):** the AI proposes words; our code decides layout and draws. AI never touches the photo or the price.
- **Worked:** fallback path and tests (route tests use a fake provider).
- **Unconfirmed:** a real live AI answer. The owner's last screenshot looked like fallback text, so check the keys on Render. An old Groq key (ending `MsSL`) leaked earlier and should be deleted at the provider; this is unconfirmed.
- **Note found in docs:** the original default `gemini-2.0-flash` was shut down on 2026-06-01, so the model name is a setting, not hard-coded.

### 3.3 Post text for four platforms (`web/src/legacy/pages/postText.ts` and test)
- **Template-built, not AI:** Facebook, WhatsApp, Facebook Reels, Instagram Reels, in English and Bangla labels, with hashtags. Guard: headline must differ from the product name; description is ignored when the words came from the basic fallback. Each is editable.
- **Worked:** unit tests pass; layout tidied in PR #134.
- **Future:** optional AI polish / "Rewrite with AI" per platform.

### 3.4 Remove background (browser): Transformers.js + ONNX Runtime Web + BiRefNet-lite (`web/src/legacy/pages/cutout.ts`)
- **Chosen by licence review** (see section 5): BiRefNet-lite is MIT (44M parameters); Transformers.js is Apache-2.0. It runs **in the user's browser** so it costs the server nothing (WebGPU fp16 first, WebAssembly fp32 fallback).
- **What did not work:** it **has never worked on the live site.** Typical failures: a numeric error from the WebAssembly runtime (for example error code `240595976`, which is a memory problem) and out-of-memory on phones/laptops. The earlier server-side Pillow cutout was dropped (handoff step "trim PR #104").
- **Plan:** try a smaller or quantized model, catch the error and show a friendly message; if still too slow, **hide the button** (the written rule in `ad-tools.md`: if too slow, the feature is hidden, not paid for). Users can still upload an already cut-out PNG.

### 3.5 AI backgrounds: Cloudflare Workers AI, FLUX.1 schnell (`backend/app/domain/ai_background.py`, PR #135)
- **Idea:** the owner wanted the ad to feel creatively designed. The AI paints only a decorative **background** (moods: festive, minimal, nature, luxury, summer, watercolour); the prompt says "no text, no people, no products". The product and price stay exact.
- **How:** `POST https://api.cloudflare.com/client/v4/accounts/{id}/ai/run/@cf/black-forest-labs/flux-1-schnell` with `{"prompt", "steps": 6}` through httpx; the answer's `result.image` (base64) is saved as `ai:backgrounds/<sha256>.<ext>` in storage. A `BACKGROUND` key pattern is validated; images are private to the ad's owner (`GET /ads/{id}/background`). Endpoints: `GET /ai/backgrounds`, `POST /ads/{id}/ai-background`. An in-process daily limit (default 5) is returned if a try fails.
- **Why Cloudflare (researched on official pages, Dec 2026):** free allocation 10,000 Neurons/day (reset 00:00 UTC); FLUX.1 schnell costs about 4.80 neurons per 512×512 tile plus 9.60 per step. FLUX.2 Klein costs more and its input format was unclear. Bria free plan: 100 free generations, but commercial rights on the free plan are not stated. Gemini image models have no free tier. The `ad-tools.md` licence rule requires "no credit card"; **whether Cloudflare asks for a card at signup is unknown**; the owner was going to check.
- **Status:** built, CI green, **not tested against real Cloudflare** (the build shell cannot reach it). The block stays hidden until both env vars are set. To switch on: add `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in Render Environment, redeploy, create an ad, use "Paint a background".

### 3.6 The editor on the Create page (`create.ts`, `create.html`, `create.css`)
The editor is **hand-built**: HTML elements over a canvas, with the same layout numbers the Pillow renderer uses, so what the user sees matches the exported picture. (The planned Konva editor was not used; see section 5.)
- **Edit in place:** double-tap detection in `pointerup` (two taps within 450 ms). Native `dblclick` never fired because the page redrew on `pointerdown`. A `typingIn` flag stops redraws while typing (otherwise typing the price kept only "9").
- **Resize:** corner handles scale text size and width; photo corner handles resize the photo; photo can be moved and zoomed inside a fixed no-scroll stage.
- **Colours:** text, price badge, button and whole-ad colours (server `fills`, `bg_color`). Verified by pixel test of a downloaded PNG.
- **Undo/redo:** capped at 10 each. **Jump buttons** (Basic info, Pieces, Edit, Colours, Words, Post description) scroll the left panel while the ad stays fixed on the right. **Download PNG:** saves the latest edit then downloads to the device.
- **Tested** only against a local stand-in server (see section 7); every change still needs one live try.

### 3.7 Photo, logo and profile images (`domain/images.py`, `api/v1/auth.py`)
- Photo size and megapixel checks (5 MB and 16 MP limits, small size is a warning only). One logo per brand. Profile photo upload with crop and zoom (`avatarCrop.ts`, migration 0008 `users.avatar_path`, endpoints `/users/me/avatar`). The new avatar does not yet show in other pages' headers.

### 3.8 Verification engine (`backend/app/verification/ads.py`)
- Code exists: price, claims, brand and photo-integrity checks. **No screen shows the results yet** and Approve is disabled. OCR (Tesseract) was in the plan (V2) but not built.

### 3.9 Storage (`domain` + `get_storage()`)
- Abstraction with local, database and S3-compatible (tested with moto) implementations. On Render free the photos and ads live **in the database** (`STORAGE_BACKEND=database`); Cloudflare R2 asked for a card, so it was avoided. Keys are content hashes.

---

## 4. Email verification (the part that is not live)

**Goal:** confirm a user's address at sign-up, and later forgot-password and notices.

**What is built (`backend/app/providers/mail.py`, `core/config.py`):**
- Two senders called with `httpx`: **Mailjet** (`https://api.mailjet.com/v3.1/send`, basic auth with API key + secret) and **Brevo** (`https://api.brevo.com/v3/smtp/email`, header `api-key`). Mailjet is preferred when its keys exist, else Brevo. Errors raise `MailError`.
- Settings: `MAILJET_API_KEY`, `MAILJET_SECRET_KEY`, `BREVO_API_KEY`, `MAIL_FROM_EMAIL`, `MAIL_FROM_NAME`. `email_enabled` is false until a sender is configured. **While email is off nobody is asked to confirm their address**, so sign-up works without it.

**Why web APIs and not SMTP:** Render's free plan blocks outgoing SMTP ports, so a normal mail library cannot work. Both services offer HTTPS APIs, which pass.

**What did not work / is blocked:**
- **Mailjet:** the account needs manual approval; support ticket **4373761 is pending**. Free allowance: 6,000 emails/month.
- **Brevo (300/day free):** the account also needs manual review. Their rep ("Sanjana", 8 Dec) asked for a website link, the email type (answer: transactional only) and a **verified sender on the website's own domain**. The owner has no custom domain, and cannot do the phone verification. A reply was drafted asking to allow single-sender address verification instead (not yet confirmed accepted).
- **Result: no real email has ever been sent.** The code is tested only with fake providers.

**To finish:** get either service approved → set the keys and `MAIL_FROM_EMAIL` in Render → test sign-up with a brand-new address in a private window → then build forgot-password by email. If both stay blocked, options are a different free API (for example a provider that allows a Gmail single sender) or leave email off for the demo and explain it honestly.

---

## 5. Tool decisions and licence review (from project doc `ad-tools.md`, checked 5 Dec 2026)

The rule: free, no card, licence allows a public product, runs in the browser or on free hosting. Not legal advice; re-read a licence before shipping.

| Job | Decision | Avoid |
|---|---|---|
| Editor | Konva (MIT) was planned; Fabric.js (MIT) fallback. **Actual build: own HTML/canvas editor** + Pillow renderer | OpenGPEX (GPL-3.0), Editx (alpha), OpenShop (pre-1.0) |
| Server render | Pillow | |
| Background removal | **BiRefNet-lite** (MIT) via Transformers.js (Apache-2.0) + ONNX Runtime Web | IMG.LY (AGPL), BRIA RMBG 2.0 (CC BY-NC, non-commercial) |
| Fonts | Google Fonts under SIL OFL, bundled (now DM Sans; docs list Inter, Source Serif 4, Hind Siliguri, Noto Serif Bengali for Bangla) | |
| Icons | Lucide (ISC), app UI only | baking Lucide icons into exported ads |
| Backgrounds | own watercolour pictures, CSS/SVG gradients, user's own photos | SVG Backgrounds (extended licence is paid) |
| Stock photos | Optional later (Unsplash, Pexels; read API terms) | making them required |
| Ad words AI | Gemini + Groq free tiers (ADR 0007) | self-hosting a model |
| Generated images | Originally "not now" (needs GPU). **Changed 11 to 14 Dec:** Cloudflare Workers AI FLUX.1 schnell (Apache-2.0 model, free daily neurons) for decorative backgrounds only | FLUX.1 dev (non-commercial), ComfyUI (GPL), Stable Diffusion RAIL-M restrictions |
| Front-end hosting | Render serves everything | GitHub Pages (forbids commercial services); Cloudflare Pages possible later |

Other models noted for later and optional: LaMa (object removal), SAM 2, Real-ESRGAN (upscaling), all need a GPU or server; Ollama for local development of the text AI only.

**Not verified:** BiRefNet-lite speed on a phone; exact weight-file licences for LaMa/Real-ESRGAN; Unsplash/Pexels API terms; Pillow/ONNX licences re-read.

---

## 6. What worked and what did not (quick list)

**Worked (verified live or by CI):** sign up and sign in; brands and products; photo upload with checks; ad rendering in 4 sizes with 5 templates and 4 backgrounds; text-fitting; AI words with fallback (fallback verified); undo/redo; saved layout; logo; per-platform post texts; admin sign-in; auto-deploy after CI; all 10 CI checks green for PRs #118 to #135.

**Built, tested locally/CI but not yet tried live:** double-tap editing and corner resize, colours, Download PNG, profile photo crop, four post formats, jump buttons, the memory fix, hero fixes on the home page.

**Did not work:**
1. Remove background in the browser (memory/numeric wasm error). Never worked live.
2. Two out-of-memory crashes (502) on 12 Dec; fix merged, awaiting live confirmation.
3. Native `dblclick` on the redrawing canvas; replaced by custom double-tap.
4. Email: both providers need manual approval; no email sent.
5. Live AI answer unconfirmed (probable fallback).
6. Cloudflare AI backgrounds: untested against the real service.
7. (Fixed in PR #138) Header profile photo missing on other pages; ad price shows "৳1,000" but the post says "৳1000".

---

## 7. How the work was tested

All of these run on every change in GitHub Actions unless marked local.

| Kind | Tool | What it covers | How to run |
|---|---|---|---|
| Unit and API tests, backend | pytest | 531 tests pass, 10 skipped (need PostgreSQL or S3; CI runs them). **92% coverage** (3,565 statements; run locally with `pytest-cov`, not yet in CI). Weakest rows: AI providers, Cloudflare, S3 storage, command-line tool | `python -m pytest --cov=backend/app -q` |
| Unit tests, frontend | vitest | 65 tests in 12 files: post text, profile photo crop, API client, pages | `cd web && npm ci && npm test` |
| E2E in a browser (Playwright) | `scripts/e2e_auth.py`, `e2e_admin.py`, `e2e_admin_page.py` | sign up, duplicate email, wrong and right password, profile, sign out, admin console | start the app, then `python scripts/e2e_auth.py http://localhost:8000` |
| E2E core feature (Playwright) | `scripts/e2e_ad.py` | makes an ad, opens the Create page, double-clicks the headline and types a new one, checks the server saved it, Download PNG gives a real 1200 x 630 picture | CI builds the React app and serves it on port 8001 |
| E2E in a browser (**Selenium**) | `scripts/selenium_auth.py` | bad email explained, sign up, wrong password refused, sign in, session known to the server, sign out closes the account area | `pip install selenium`, then `python scripts/selenium_auth.py http://localhost:8000 --show` |
| API tests (**Postman**) | `docs/postman/AdBanao.postman_collection.json` | 25 requests, positive and negative: health, sign up (duplicate, bad email, short password), profile, brands (duplicate, missing name, rude name, unknown id), products (price parsing, unclear price), sign out, signed-out access (401), wrong password, sign in. Assertions on status codes and response bodies | import into Postman, or `npx newman run docs/postman/AdBanao.postman_collection.json --env-var baseUrl=http://localhost:8000` |
| Smoke test | `scripts/smoke_test.py` | the API end to end; a second user cannot see the first user's data | `python scripts/smoke_test.py http://localhost:8000` |
| Code quality | SonarQube Cloud (automatic analysis, organisation `shimu-i`) | bugs, vulnerabilities, code smells, duplication, Quality Gate. Coverage shows no data because coverage is not sent from CI yet; the Quality Gate may show failed for that reason | sonarcloud.io dashboard |

- **Local stand-in server:** a stand-in server runs the real Pillow renderer with fake AI and mail so Playwright can drive the Create page (colours, download pixel check, jump buttons, AI-background switch). This does **not** replace a live try.
- **Local run without PostgreSQL:** `cd backend` then `DATABASE_URL=sqlite:///./e2e.db python -m uvicorn app.main:app --port 8000`.
- **Still to do:** a smoke test against the live site after each deploy; send coverage to SonarQube from CI (needs `pytest-cov` in the locked requirements and a `SONAR_TOKEN` secret).

---

## 8. Size of the work and status tables

| Measure | Count |
|---|---|
| Backend code (`backend/app`) | about 6,000 lines |
| Backend tests | about 340 test functions |
| Frontend (`web/src`) | about 7,500 lines |
| API endpoints | about 52 |
| Migrations | 8 |
| Merged PRs this phase | #118 to #135 |

### Backend
| Area | Done | State | Left |
|---|---|---|---|
| Accounts, sessions, roles | 90% | Live | Forgot password by email, Google sign-in |
| Email | 60% | Built, **off**; Mailjet ticket 4373761 and Brevo review pending | Approval, env keys, test |
| Profile and photo | 85% | Merged, not tried live | Try live; header avatar |
| Brands and logos | 85% | Built | Verify live |
| Products and photo upload | 90% | Live | None known |
| Ad words (Groq/Gemini + fallback) | 80% | Built | Confirm live AI key |
| Ad renderer (Pillow) | 90% | Built, memory fix merged | Confirm live memory |
| Saved ads and history | 85% | Live | Approve/export |
| Post texts, 4 platforms | 85% | Built | AI polish (optional) |
| AI backgrounds (Cloudflare) | 70% | Built, untested live | Set 2 env vars, try, handle errors |
| Verification checks | 60% | Engine only | Results screen |
| Approval and export | 45% | Download works, Approve disabled | Approve flow |
| Admin console, activity log, CSV, stats | 60 to 70% | Built | Full admin pass |

### Frontend
| Area | Done | State | Left |
|---|---|---|---|
| Home page | 90% | Live | Phone check |
| Sign in / sign up | 80% | Live | Terms and Privacy links point to `#` |
| Dashboard | 75% | Live | Show profile photo |
| Profile | 85% | Crop/zoom built | Try live |
| **Create page** | 90% | Full editor built | Try live; phone |
| Remove background | 40% | Never worked live | Smaller model or hide |
| Verification results screen | 10% | Not built | Build |
| Approve | 45% | Disabled | After verification |
| Bangla on ads | 20% | Page switches; picture text unchecked | Raqm + font check |
| Mobile layout | 40% | Not touch-tested | Phone pass |

### Full stack and quality
| Area | Done | Left |
|---|---|---|
| Deploy pipeline | 95% | None |
| Automatic tests | 90% | Unit, Playwright, Selenium and Newman all run in CI. Left: coverage in CI and SonarQube, live smoke after deploy |
| Security and secrets | 85% | Confirm old Groq key deleted |
| Free-server stability | 70% | Confirm live |
| Cleanup | 30% | Remove old `frontend/` (note visual-match), Node 20→24 actions, PR #93 decision |
| Demo rehearsal | 0% | Before 17 Dec |

| Layer | Estimate |
|---|---|
| Backend | about 83% |
| Frontend | about 77% |
| Full stack | about 65% |
| **Whole project for 17 Dec** | **about 74%** |

---

## 9. Plan

### Before 17 Dec, in order
1. Set `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in Render (only if signup needs no card); try "Paint a background"; report the exact message if it fails.
2. Try live and report anything odd: Download PNG, double-tap editing, colours, profile photo, four post formats, no 502 with large photos.
3. Remove background: smaller model or safe error, else hide.
4. Verification results on the Create page ("Verified / Issue found / Cannot verify"), then Approve.
5. Phone pass (touch editing).
6. Terms and Privacy links (`/next/privacy`) and a contact address.
7. Email: finish Mailjet or Brevo approval, set keys, then forgot-password.
8. Live smoke test after each deploy and coverage in CI (the Postman collection and Selenium test are done).
9. Rehearse the full flow with a brand-new account in a private window.

### After the demo (from project docs)
- Roadmap goals not finished (`docs/07-roadmap.md`): P1/P2 hosting decisions and protected `main`; P7 proven auto-deploy and rollback; P9 move remaining pages to React and remove old HTML; P10 hardening (rate limits, password reset, security headers, Sentry, nightly backup with tried restore); P11 staging and tagged releases; V2 OCR check with Tesseract; V3 claim verification; V5 one-click fixes; U-series screens.
- Sign in with Google; saved-ads gallery with search, duplicate and one-click resize; brand colours per brand; more templates and backgrounds.
- Konva-style layer panel (select, hide, duplicate, reorder), photo filters (brightness, contrast, saturation).
- "AI Creative Studio" (lifestyle scenes, inpainting with Diffusers, LaMa object removal, Real-ESRGAN upscaling): only as a separate switched-off-by-default service, needs a funded GPU.
- Stock photo picker (Unsplash/Pexels) as an optional extra.
- Bangla on the ad picture; AI "Rewrite" for post text; FLUX.2 Klein as an alternative to schnell.
- Admin console full pass; Node 20→24 actions; decide on PR #93 plan doc.
- Posting directly to Facebook/Instagram pages (needs platform app review) and paid plans only if the project continues past the course.

---

## 10. Setting up your own copy (Render + a PostgreSQL database)

Anyone can clone the repo and run their own live copy with only a **GitHub account, a Render account and one free PostgreSQL database**. No card and no domain are needed. The database the live site uses today is **Neon**. Any PostgreSQL works because the app only needs one `DATABASE_URL`; **Supabase** is plain PostgreSQL too (see 10.2, but this route has **not been tried** on this project). SQLite is not accepted online: `DATABASE_URL` must start with `postgresql://` or `postgres://`.

### 10.1 Get the code
1. On GitHub, **fork** `Shimu-I/ad-banao` (or clone and push to your own repo). Keep the branch `step-01-repo-setup`; `render.yaml` deploys from the branch you choose in Render.
2. Never commit `.env` or any key. `.env.example` is the template.

### 10.2 Create the database (free)
**Option A, Neon (what we use):** neon.tech → new project → copy the **direct** connection string (not the pooled one) ending `?sslmode=require`.

**Option B, Supabase:** supabase.com → new project (note the database password) → **Connect** → copy a PostgreSQL connection string. Prefer the **Session pooler** string (port 5432) because Supabase's direct host can be IPv6-only. Replace `[YOUR-PASSWORD]` with your password and add `?sslmode=require` if it is missing. Do not use the Transaction pooler (port 6543): migrations need a normal session. Expect to test this once; we have not run AdBanao on Supabase. Supabase's own extras (its auth, storage, API) are **not used**; AdBanao keeps its own accounts and keeps photos inside the database.

Keep the string private. It goes only into Render (next step).

### 10.3 Deploy on Render
1. render.com → connect your GitHub account → **New → Blueprint** → choose your repo and branch `step-01-repo-setup`. Render reads `render.yaml` and shows one web service `adbanao` (Docker, free plan, Singapore).
2. Fill the values marked as private:
   - `DATABASE_URL`: the string from 10.2.
   - `FRONTEND_ORIGIN`: `https://adbanao.onrender.com` (if that name is taken, Render adds letters; correct it afterwards in **Environment**).
   - `GEMINI_API_KEY`, `GROQ_API_KEY`: optional. Without them the app still works and uses basic fallback words.
3. **Apply.** The first build takes a few minutes. On start the container runs the Alembic migrations (0001 to 0008) on your database, then serves the site.
4. Check `https://<your-address>/health` and `/health/db`. Open the home page; sign up; create a brand and a product; make an ad.
5. Free plan sleeps after 15 minutes; the first visit after that takes about a minute.
6. `STORAGE_BACKEND=database` is already set in `render.yaml`, so photos and ads live in your database and no bucket is needed.

### 10.4 Optional extras (all are environment variables in Render, never in git)
| Feature | Variables | Where to get it |
|---|---|---|
| AI words | `GROQ_API_KEY` (and/or `GEMINI_API_KEY`) | console.groq.com, aistudio.google.com (free tiers) |
| AI backgrounds | `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | Cloudflare dashboard, Workers AI (check whether signup asks for a card) |
| Email | `MAILJET_API_KEY`, `MAILJET_SECRET_KEY`, `MAIL_FROM_EMAIL` or `BREVO_API_KEY`, `MAIL_FROM_EMAIL` | Mailjet or Brevo (both need account approval; see section 4) |
| First admin | `ADMIN_BOOTSTRAP_EMAIL`, `ADMIN_BOOTSTRAP_PASSWORD`, `ADMIN_BOOTSTRAP_SECRET_WORD` | choose your own; or run `python -m app.cli make-admin you@example.com` from your PC with `DATABASE_URL=<string> APP_ENV=production` (see `docs/22-admin.md`). `ADMIN_EMAILS` is ignored online |

After saving an environment variable, Render restarts the service by itself.

### 10.5 Run it on your own computer instead
- Linux/macOS: `./start-adbanao.sh`; Windows: `start-adbanao.ps1`. It starts PostgreSQL in Docker, migrates, creates a local admin with random credentials in `.env`, and runs the site. No-Docker quick start: `./apply-fix.sh --sqlite`.
- Manual: copy `.env.example` to `.env`, set `DATABASE_URL` (local Docker default works), `make setup`, `make test`, `make run`. Details: `docs/26-run-adbanao.md`, `docs/16-linux-setup.md`, `docs/20-test-on-your-pc.md`.
- Web app: Node 24, `cd web && npm ci && npm run build`.

### 10.6 Turn on automatic deploys and the checks
GitHub Actions run by themselves on your fork (Actions tab → enable). `autoDeployTrigger: checksPass` in `render.yaml` makes Render deploy a merge only after the checks pass. The `visual-match` check needs the old `frontend/` folder, so do not delete it until that check is changed.

### 10.7 Common problems
| Symptom | Likely cause |
|---|---|
| Service fails to start, "DATABASE_URL must be a PostgreSQL address" | URL missing or not `postgresql://` |
| Database connection or SSL error | missing `?sslmode=require`; wrong password; used a pooled/transaction string |
| 502 Bad Gateway on big photos | out of memory on the 512 MB plan; look for `oomKilled` in Render events (fixed in PR #130) |
| Sign-in works but no AI words | no key set, or provider key expired; page then shows the basic fallback note |
| No confirmation email | email is off until a sender is set up and approved |

## 11. How to start from here (for a newcomer)

1. Clone the repo and read `README.md`, then `docs/PROGRESS.md`, `docs/07-roadmap.md`, `docs/26-run-adbanao.md` (run locally) and `docs/33-ad-tools.md`.
2. Run the backend tests with SQLite (`make test`, see `docs/16-linux-setup.md`); the web build needs Node 24.
3. Main code: `backend/app/api/v1/ads.py` (ad endpoints), `backend/app/rendering/` (picture), `backend/app/domain/` (rules), `backend/app/providers/` (AI and mail), `web/src/legacy/pages/create.ts` (editor).
4. Make small PRs; wait for the 10 checks; merge; Render deploys itself.
5. Secrets go only in Render Environment settings.
6. Check Render events and logs first when the live site returns 502 (look for `oomKilled`).

## 12. Honest limits
- Remove background has not worked live.
- The bad-word filter and Gemini photo check (PR #139) and the header profile photo fix (PR #138) are merged. The photo check only works once `GEMINI_API_KEY` is set in Render; without it photos are saved and marked "not checked".
- SonarQube coverage is empty and its Quality Gate may be red; coverage is not sent from CI yet.
- Post text is template-built; AI writes only headline, tagline, description and button words.
- No real email has been sent.
- Cloudflare AI backgrounds are not tested against the real service.
- The local browser tests use a stand-in server, so every change still needs one live try.
