# E2E: Selenium end-to-end test cases

Stack: `docker compose -f compose.test.yml up` (API with AI_FAKE, MAIL_SINK=file, DNS_FAKE, OAUTH_FAKE_IDP; Postgres; SPA).
Tooling: Selenium 4 + pytest + page objects in `tests/e2e/pages/`; Chrome headless in CI (`--window-size=1366,900`), plus a
mobile run (`--window-size=390,844`, touch emulation) for the P1-tagged journeys. Explicit waits only (no sleep). A screenshot is
saved after every step (`reports/e2e/<test-id>/<nn>-<step>.png`) and attached to Allure. Selectors use `data-testid` only.
Accessibility: axe-core injected on every page visited; 0 serious/critical violations (SEC/A11Y gate).

| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| E2E-AUTH-001 | Sign up and verify email | P0* | open /; Sign up; fill name, email, password; submit; read code from mail sink; enter code | lands on dashboard; header shows name; "email confirmed" toast | P1 |
| E2E-AUTH-002 | Sign in / sign out | P0* | sign in with existing user; open avatar menu; Sign out | dashboard then home; protected URL /dashboard redirects to sign-in | P1 |
| E2E-AUTH-003 | Wrong password message | P1 | sign in with wrong password | generic error; no field reveals which part was wrong | P1 |
| E2E-AUTH-004 | Disposable email refused | P3 | sign up with x@mailinator.com | inline error "use a permanent email" ; no account | P1 |
| E2E-AUTH-005 | Google sign-in (fake IdP) | P8 | click "Continue with Google"; fake IdP consent; approve | dashboard; profile shows Google linked | P1 |
| E2E-AUTH-006 | Password reset | P3 | Forgot password; open link from sink; set new; sign in | succeeds with new password only | P1 |
| E2E-AD-001 | First ad, happy path | P0* | new user: add brand, product (name, price 285, photo fixture), Create ad | ad image visible; AI-labelled text; saved as Draft, and the page checks it at once: Verified, not yet approved | P1 |
| E2E-AD-002 | Edit on the ad | P1 | double-click headline, type; drag price; change template; undo; redo | preview updates; saved indicator; reload keeps edits | P1 |
| E2E-AD-003 | Verify, approve, download | P0* | run checks; see list; Approve; Download | checks show Verified; Approve enabled only after; file downloaded (PNG, size > 10 KB, sha256 equals /download bytes) | P1 |
| E2E-AD-004 | Edit cancels approval | P0* | after approval, change tagline | approved badge gone; Download disabled; message shown | P1 |
| E2E-AD-005 | Price change detected | P1 | change product price; reopen ad; run checks | price check "Issue found" with suggestion | P1 |
| E2E-AD-006 | Bangla ad | P5 | switch language to বাংলা; create ad | Bangla text on image (OCR read-back matches) | P1 |
| E2E-AD-007 | Brief to three variants | P5 | fill brief (goal Offer, audience Family shoppers); generate | 3 variants with reasons; pick one -> version 1 | P1 |
| E2E-AD-008 | Scorecard fix | P6 | variant with low contrast; click Fix | finding turns green; Approve enabled | P1 |
| E2E-CAT-001 | Brand and product management | P4 | create, rename, archive, restore brand and product | lists update; archived hidden by default | P2 |
| E2E-ADMIN-001 | Admin console | P1 | admin sign-in with secret word; search user; suspend; export CSV | user suspended (their next request 403); CSV downloaded | P1 |
| E2E-I18N-001 | Language switch | P1 | toggle EN/BN on every page | no untranslated keys (no "common." strings visible) | P2 |
| E2E-MOB-001 | Mobile journey | P4 | E2E-AD-001 + AD-003 at 390x844 | all controls reachable; no horizontal scroll | P1 |
| E2E-SEC-001 | XSS payloads rendered inert | P1 | product name `<img src=x onerror=alert(1)>`; open pages | no alert; text shown literally | P1 |
| E2E-SMOKE-001 | Post-deploy smoke (live) | P0* | smoke account: sign in, open dashboard, open latest ad, sign out | all pages load < 5 s after wake | P1 |
| E2E-AD-009 | Approve and share from the gallery | P4 | gallery, open the ad, approve, download, share, filter; edit; go back to version 1 | the file equals /download; the filter survives Back; an edit and going back both need a new approval | P1 |
| E2E-APP-001 | Installable and still | P4 | Chrome reads the manifest and icons; ask for less motion, open home, dashboard, profile, create; the top bar on a phone | no manifest error, right types; no animation or transition runs; the switch does not cover the name | P1 |
| E2E-AUTH-007 | Ended session | P4 | delete the session cookie, open the profile, sign in | sign-in page with a return path; the profile opens again | P1 |

`P0*` = a minimal version is built in P0 for the demo (P0-09), then expanded in P1-15.
