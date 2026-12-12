# AdBanao progress report

Written 12 Dec 2026. Deadline for the faculty demo: **17 Dec 2026**. Live site: https://adbanao.onrender.com (Render free Docker service, Neon free Postgres, free tiers only).

How to read the percentages: they are my own honest estimate of how much of each area is built *and working*, not a measured figure. "Built" means the code exists and CI passes. "Verified live" means someone actually tried it on the live site. Several things are built but not yet verified live; they are marked.

## 1. Size of the work so far

| Measure | Count |
|---|---|
| Backend code (Python, `backend/app`) | about 5,800 lines |
| Backend tests | about 337 test functions, about 4,100 lines |
| Frontend code (`web/src`: TypeScript, HTML, CSS) | about 6,800 lines |
| Frontend tests | about 60 |
| API endpoints | 49 |
| Database migrations | 8 |
| Automatic checks on every change | 10 (Docker image, start script on SQLite and Postgres, tests on SQLite and Postgres, web build and tests, end-to-end, dependency lock, page pictures, home-page pixel match) |

## 2. Backend (server, database, AI)

| Area | Done | State | Left |
|---|---|---|---|
| Accounts: sign up, sign in, sessions, roles | 90% | Built, verified live | Forgot-password by email, Sign in with Google |
| Email (verification, notices) | 60% | Built (web-API senders, because Render free blocks SMTP). **Off** until Mailjet is approved and keys are set | Mailjet approval (ticket 4373761), set 3 env vars in Render, test with a brand-new address |
| Profile: details, photo upload | 85% | Built and merged. Photo upload not yet tried live | Try live; show the photo on other pages' header |
| Brands and logos (one logo per brand) | 85% | Built, tested | Verify live |
| Products and photo upload (size/megapixel checks) | 90% | Built, verified live | None known |
| Ad text generation (Groq or Gemini, plain-text fallback) | 80% | Built. The page now says when the AI wrote the words and when it did not | Confirm the AI key works live; optional AI polish of the post text |
| Ad picture renderer (Pillow): 4 sizes, 5 colour templates, backgrounds, layout, photo position and zoom, colours | 90% | Built, 27 tests. Rewritten this week to stop 502 crashes (big photos decoded small, one picture at a time) | Check memory use live after the deploy |
| Saved ads: picture and scene saved, undo history on the page | 85% | Built, verified live | Approval and export (below) |
| Post text per platform (Facebook, Instagram, WhatsApp, short) | 80% | Built; template-built from the user's own details | Optional AI polish; Bangla wording check |
| Checks of the ad (price, text against the product) | 60% | Engine exists | The page that shows "Verified / Issue found / Cannot verify" |
| Approval and PNG export | 20% | Buttons exist but are disabled | Approve flow, download PNG, "approval cancelled by edit" rule is already in place |
| Admin console | 60% | Admin sign-in works live | Full pass over every admin screen |
| Activity log, CSV export, admin stats | 70% | Built | Check in the admin pass |

## 3. Frontend (what people see)

| Area | Done | State | Left |
|---|---|---|---|
| Home page (hero, features, how it works, examples, FAQ) | 90% | Live. Today's fixes: refresh starts at the hero; hero fills the screen; no cut-off shadow | Check on a phone |
| Sign in / sign up | 80% | Live | Terms and Privacy links point to `#` (should be `/next/privacy`) |
| Dashboard | 75% | Live | Show the uploaded profile photo in the header |
| Profile page | 85% | Photo crop and zoom built this week | Try live |
| **Create page** (the main feature) | 80% | Built: photo, name, price, backgrounds, edit the words, post text per platform, undo and redo (10 each), fixed ad on the right, sizes, logo, move and resize, **double-click to type, drag any corner to resize, colours for text, badge, button and the whole ad** | Try everything live; phone use; the colour and double-click changes are merged only after this report's PR |
| Remove background (in the browser) | 40% | Built, **has never worked live**. Last live error was a numeric memory error from the model | Switch to a smaller model, or catch the error and hide the button |
| Verification results screen | 10% | Not built | Show the results on the create page |
| Approve and download | 20% | Disabled | Build it |
| Admin pages | 60% | Live | Full functional pass |
| Bangla text on ads | 20% | Page switches language; picture text in Bangla not checked | Font and wording check |
| Mobile and phone layout | 40% | Page layouts shrink; the new editing is not tested on touch screens | Phone pass |

## 4. Full stack, deploy and quality

| Area | Done | State | Left |
|---|---|---|---|
| Deploy pipeline (GitHub, CI, Render auto-deploy) | 95% | Working; each change takes about 6 minutes to go live | None |
| Automatic tests | 70% | 10 checks per change, 400 or so tests | Postman/Newman collection, Selenium, live smoke test (planned in the handoff) |
| Security and secrets | 85% | Keys only in Render settings | Confirm the old leaked Groq key (ending MsSL) was deleted |
| Stability on the free server (512 MB) | 60% | Two crashes today from running out of memory; fix merged | Watch after deploy; reduce memory more if it happens again |
| Cleanup | 30% | | Remove the old `frontend/` HTML, Node 20 to 24 action versions, decide on PR #93 plan doc |
| Demo rehearsal | 0% | | Do before 17 Dec |

## 5. Overall estimate

| Layer | Rough completion |
|---|---|
| Backend | about 80% |
| Frontend | about 70% |
| Full stack (deploy, tests, polish) | about 65% |
| **Whole project, for the 17 Dec demo** | **about 70%** |

The main demo path, "one form, an ad picture, the words and a post text, edited by the user", works. The two missing pieces of the story are **verification shown to the user** and **Approve and download**, plus the unproven **Remove background**.

## 6. Plan

### Before 17 Dec (in this order)
1. Confirm the memory fix on the live site (edit, save and dashboard with large photos).
2. Remove background: smaller model or a safe fallback, so the button either works or is hidden.
3. Verification results on the create page.
4. Approve and Download PNG.
5. Phone pass on the create page (touch: double-tap to type, drag corners).
6. Terms and Privacy links; privacy-page contact address.
7. Mailjet keys once approved, then forgot-password by email.
8. Demo rehearsal and a test run of the whole flow with a brand-new account in a private window.

### After the demo (future)
- Sign in with Google.
- AI polishing of the post text, and a "Rewrite with AI" for each platform.
- More templates, more background pictures, brand colours saved per brand.
- Bangla text on the picture, checked with a Bangla reader.
- A saved-ads gallery with search, duplicate and resize to another platform in one click.
- Posting straight to Facebook and Instagram pages (needs their app review; not free-tier friendly to rush).
- Paid plans and limits, only if the project goes past the course.

## 7. Known honest limits
- Remove background has not worked live yet.
- Post text is built from templates; the AI writes only the headline, tagline, description and button words.
- No real email has been sent yet.
- The browser tests here use a stand-in server, so every change still needs one live try.
