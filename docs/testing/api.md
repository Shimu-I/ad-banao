# API: API test cases

Runner: pytest + httpx against the app (in-process for CI speed; `--base-url` for the deployed app). Base path `/api/v1`.
Every response is also validated against the OpenAPI schema (Schemathesis `from_asgi` validation helper).
Error bodies use the envelope `{error:{code,message,details,request_id,words}}` from P2-14 (`words` from P6-09); before that, FastAPI `detail`.
Fixture `user_a` / `user_b`: verified users with one brand, one product (with photo) each. `admin`: admin-verified session.

## AUTH and session
| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| API-AUTH-001 | Sign up | P1 | POST /auth/signup {email, password "blue-River-42", display_name} | 201; body has email (lower-case), no password fields; Set-Cookie adbanao_session HttpOnly, SameSite=Lax, Path=/, Secure in production | P1 |
| API-AUTH-002 | Duplicate email (case-insensitive) | P1 | sign up "A@x.co" then "a@x.co" | 409 "already exists" | P1 |
| API-AUTH-003 | Weak password | P1 | password "12345678" | 422 with policy message | P1 |
| API-AUTH-004 | Sign in | P1 | POST /auth/login correct | 200; new cookie; session row created | P1 |
| API-AUTH-005 | Wrong password vs unknown email | P1 | wrong password; unknown email | both 401 with identical body (no enumeration) | P1 |
| API-AUTH-006 | Suspended user | P1 | admin suspends user; user calls /users/me | 403 "suspended" | P1 |
| API-AUTH-007 | Sign out | P1 | POST /auth/logout then GET /users/me | 204; then 401; cookie cleared | P1 |
| API-AUTH-008 | Expired session | P1 | session expires_at in past | 401 "Session expired"; row deleted | P1 |
| API-AUTH-009 | Change password | P1 | POST /users/me/password with old/new | 204; old password fails login; other sessions revoked (P3-02) | P1 |
| API-AUTH-010 | Profile update | P1 | PATCH /users/me {display_name, language "bn"} | 200 values saved; language outside en/bn -> 422 | P1 |
| API-AUTH-011 | Avatar upload/get/delete | P1 | POST png 400x400; GET; DELETE | 200; image bytes; 200 has_avatar false | P2 |
| API-AUTH-012 | Admin sign-in needs secret word | P1 | POST /auth/admin-login with wrong word; right word | 401; 200 session admin_verified | P1 |
| API-AUTH-013 | Admin routes guard | P1 | GET /admin/overview as: anonymous, user, admin via normal login, admin-verified | 401, 403 "Admins only.", 403 "Admin sign-in required.", 200 | P1 |
| API-AUTH-014 | Signed-out requests are refused | P1 | every non-public route without a cookie (generated from the route table) | 401 "Not signed in", never 200 or 500 | P1 |
| API-AUTH-015 | /users/me is the caller | P1 | two users sign up in turn; each GET /users/me; role field | each sees only their own profile and role | P1 |

## EMAIL verification (genuine email, P3-13/14)
| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| API-EMAIL-001 | Disposable address refused | P3 | sign up x@mailinator.com | 422 code "disposable_email" | P1 |
| API-EMAIL-002 | Undeliverable domain refused | P3 | sign up x@no-mx-domain.invalid (fake DNS) | 422 "undeliverable_domain" | P1 |
| API-EMAIL-003 | Code sent on sign-up | P3 | sign up valid address | mail sink has 1 message with a 6-digit code and a link; user email_verified_at null | P1 |
| API-EMAIL-004 | Unverified user blocked from creating | P3 | POST /brands, POST /products/{id}/ads before verify | 403 "Confirm your email first" | P1 |
| API-EMAIL-005 | Verify with code | P3 | POST /auth/email/verify {code} | 200; email_verified_at set; code consumed (reuse -> 400) | P1 |
| API-EMAIL-006 | Verify with link token | P3 | GET link from mail | 303 to app; verified | P1 |
| API-EMAIL-007 | Wrong code attempts | P3 | 5 wrong codes, then correct | 5x 400; 6th 429/400 "request a new code" | P1 |
| API-EMAIL-008 | Resend cooldown | P3 | POST /auth/email/send twice within 60 s | second 429 with Retry-After | P1 |
| API-EMAIL-009 | Expired code | P3 | advance clock 11 min | 400 "expired" | P1 |
| API-EMAIL-010 | Password reset request does not leak | P3 | POST /auth/password/forgot for known and unknown address | both 202 identical; mail only for known | P1 |
| API-EMAIL-011 | Password reset complete | P3 | POST /auth/password/reset {token,new} | 204; all sessions revoked; token single-use | P1 |
| API-EMAIL-012 | Mail not set up or failing | P1 | EMAIL_ENABLED off at sign-up; mail provider error at sign-up, then send again | nobody asked to confirm; sign-up still works and "send again" reports the failure | P1 |

## OAUTH (P8-19 and P8-20), against the fake identity provider
| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| API-OAUTH-001 | Start | P8 | GET /auth/oauth/google/start | 302 to IdP with response_type=code, scope "openid email profile", state, nonce, code_challenge S256, exact redirect_uri | P1 |
| API-OAUTH-002 | Callback creates verified account | P8 | callback with valid code (new email, email_verified true) | 302 to app; user created, email_verified_at set; oauth_accounts row (provider, subject) | P1 |
| API-OAUTH-003 | Callback signs in existing linked user | P8 | same subject again | same user id; new session | P1 |
| API-OAUTH-004 | State mismatch | P8 | callback with altered state | 400 "oauth_state_invalid"; no session | P1 |
| API-OAUTH-005 | Replay | P8 | reuse same code/state | 400; no second session | P1 |
| API-OAUTH-006 | Existing password account with same email | P8 | callback for email of existing account | no auto-link; 302 to "sign in to link" page | P1 |
| API-OAUTH-007 | Link from settings | P8 | signed in, POST /users/me/oauth/google/link -> callback | linked; GET /users/me shows providers ["google"] | P1 |
| API-OAUTH-008 | Unlink last method | P8 | OAuth-only user unlinks google | 409 "set a password first" | P1 |
| API-OAUTH-009 | Provider error | P8 | callback ?error=access_denied | 302 to sign-in with message; no account | P1 |

## Catalogue (brands, products, images)
| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| API-BRAND-001 | Create and list | P1 | POST /brands {name}; GET /brands | 201; list contains it | P1 |
| API-BRAND-002 | Duplicate name (case-insensitive, active only) | P1 | create "Rongdhonu" twice; archive first; create again | 409; then 201 | P1 |
| API-BRAND-003 | Archive and restore | P1 | archive; PATCH; restore | archived true; PATCH 409; restore OK | P1 |
| API-BRAND-004 | Logo upload rules | P1 | 63 px logo; 200 px PNG | 422 too small; 200 | P1 |
| API-PROD-001 | Create product | P1 | POST /products {brand_id, name, price 285, original_price 320, currency BDT, unit 500ml} | 201 values echoed; price as string "285.00" | P1 |
| API-PROD-002 | Validation | P1 | price -1; original < price; currency "XYZ"; name "" | 422 each (CHECK constraints after P3-04) | P1 |
| API-PROD-003 | Bad words refused | P1 | name containing a moderation word | 422 code inappropriate_text | P1 |
| API-PROD-004 | Photo upload | P1 | 800x800 JPEG | 200; warnings []; GET /photo returns identical bytes (sha256 equal) | P1 |
| API-PROD-005 | Duplicate photo warning | P1 | same photo on second product | 200 with warning duplicate_image | P2 |
| API-PROD-006 | Readiness | P1 | product without photo | can_render false; issue missing_image | P1 |
| API-PROD-007 | Generate copy (fake AI) | P1 | POST /products/{id}/generate-copy | 200 source "fake"; grounded; nothing persisted | P1 |
| API-PROD-008 | Generate copy, AI off | P1 | no providers | 200 source "basic" with warning | P1 |
| API-BRAND-005 | Brand validation, update and no delete | P1 | POST bad colour; PATCH then GET; DELETE | 422; values saved; 405 (archive instead) | P1 |
| API-IMG-001 | Signed picture links | P3 | owner, other user, admin with a bucket | 307 with a 5 minute address; 404 for others | P1 |
| API-PROD-009 | Product lifecycle | P1 | create without price; brand missing or archived; same name twice in a brand; PATCH one field; archive and restore; readiness for an unknown id | saved incomplete; 404/409; 409; only that field changes; archived hidden then back; 404 | P1 |
| API-PROD-010 | Copy request rules | P1 | generate-copy for a product that is not ready; unknown language; unknown product | 409 with issues; 422; 404 | P1 |
| API-PROD-011 | Photo content check | P1 | upload a photo the vision check calls unsuitable; a photo the check could not read | 422, nothing saved; saved with a note that it was not checked (never "passed") | P1 |

## Ads, verification, approval, download
| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| API-AD-001 | Create draft | P1 | POST /products/{id}/ads {size fb, template forest} | 201 status draft; image_url works (PNG 1200x630) | P1 |
| API-AD-002 | Product not ready | P1 | product without photo | 422 with issues list | P1 |
| API-AD-003 | Invalid choices | P1 | size "tiktok" | 422 naming valid sizes | P1 |
| API-AD-004 | Edit resets approval | P0 | verify, approve, PATCH headline | approved false; status draft | P1 |
| API-AD-005 | Empty text rejected | P1 | PATCH {headline: null} | 422 | P1 |
| API-AD-006 | Layout edit persisted | P1 | PATCH layout photo x/y/zoom | GET returns same layout; image ETag changed | P1 |
| API-AD-007 | Rewrite | P1 | POST /ads/{id}/rewrite {field "headline"} with fake AI | 200 new headline; copy_source updated | P2 |
| API-AD-008 | Rewrite unavailable | P1 | AI off | 409 and ad unchanged | P1 |
| API-AD-009 | List pagination | P1 | 60 ads; GET /ads?limit=50; next page | 50 then 10; newest first | P1 |
| API-VER-001 | Verify clean ad | P1 | POST /ads/{id}/verify | result verified; status verified; checks price/claims/brand/integrity/quality | P1 |
| API-VER-002 | Verify after product price change | P1 | change price, verify | issue_found; status needs_fix; critical price check | P1 |
| API-VER-003 | Stale report flagged | P1 | verify, edit, GET /verification | current false | P1 |
| API-APPR-001 | Approve requires current verified report | P0 | approve without verify; after verify | 409 not_verified; 200 approved | P1 |
| API-APPR-002 | Download gated | P0 | GET /ads/{id}/download before and after approval | 409 not_approved; 200 attachment PNG | P1 |
| API-APPR-003 | Approval bound to version | P3 | approve v2; edit -> v3; download | 409; GET /ads/{id}/versions shows v2 approved, v3 current | P1 |
| API-APPR-004 | Blocking finding prevents approval | P6 | version with contrast failure | approve 409 with rule codes | P1 |
| API-AD-010 | Edits redraw the ad | P1 | PATCH headline; PATCH the same words again | new PNG and content hash, text marked edited by the user; resending identical words changes nothing | P1 |
| API-AD-011 | Post text saved with the ad | P1 | create an ad with post text; GET | post text returned unchanged | P1 |
| API-AD-012 | AI background | P1 | paint a background with the fake image provider; another user fetches it | stored, used in the ad, private to the owner | P1 |
| API-AD-013 | Ads by status | P4 | GET /ads with each status, with a product, in pages, with an unknown status, from another workspace | only the ads in that status of v_ad_state; 422; empty | P1 |
| API-APPR-005 | Picture of a version | P4 | GET /ads/{id}/versions/{n}/image after an edit; unknown version; lost file; another workspace; with a bucket | the picture of that version; 404; 404; 404; a short-lived address | P1 |
| API-RND-001 | Render spec | P4 | GET /render/spec; again with its ETag (plain, weak, in a list); each background | 200 with ETag and private cache; 304; JPEG; unknown background 404 | P1 |
| API-RND-002 | Preview of unsaved changes | P4 | POST /render/preview with changes, without, with invalid ones, with a price or photo key, for another workspace, 151 times | the picture saving would give; no version, file or lost approval; 422; 422; 404; 429 | P1 |
| API-VER-004 | Unsupported claim needs a fix | P1 | ad text with a claim not in the facts; verify | issue_found on claims; status needs_fix | P1 |

## Jobs, rate limits, quotas, admin, health
| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| API-JOB-001 | Async generation | P2 | POST generate -> 202 {job_id}; poll | queued -> running -> succeeded; result links ad version | P1 |
| API-JOB-002 | Job ownership | P2 | user_b polls user_a job | 404 | P1 |
| API-RATE-001 | Login brute force | P2 | 11 failed logins from one IP in 5 min | 11th 429 with Retry-After | P1 |
| API-QUOTA-001 | AI background quota persists | P3 | use daily limit; restart app; try again | 429 "today" | P1 |
| API-ADMIN-001 | Users list and filters | P1 | GET /admin/users?q=&role=&status= | filtered, paginated | P2 |
| API-ADMIN-002 | Cannot demote last admin | P1 | PATCH last admin role user | 409 | P1 |
| API-ADMIN-003 | CSV export safe | P1 | user named "=HYPERLINK(..)"; GET /admin/export/users.csv | cell starts with "'" | P1 |
| API-HEALTH-001 | Liveness/readiness | P2 | GET /health, /health/ready | 200; ready reports db ok | P1 |
| API-HEALTH-002 | Provider status leaks nothing | P1 | GET /health/providers | lists provider names/booleans only; no keys, no model errors with secrets | P1 |
| API-ADMIN-004 | Overview and activity feed | P1 | overview 7d/today/custom (missing, reversed, unknown period); activity by group, event type, period | 7 points per series, totals; 422 for bad ranges; filtered items; 422 for unknown event type | P1 |
| API-ADMIN-005 | User detail | P1 | GET /admin/users/{id}; unknown id | profile without password_hash, recent events (signup, brand_created, product_created); 404 | P1 |
| API-ADMIN-006 | May this session use the console | P4 | GET /admin/session as: anonymous, user, admin via normal login, admin-verified | 401, 403, 403, 204 | P1 |
| API-NOTIF-001 | My notifications | P4 | an admin writes to one person; that person reads the list, marks one read, then all | newest first with the unread count; `read` true for the one; unread 0 after all | P2 |
| API-NOTIF-002 | Nobody reads or marks another person's | P4 | mark another person's notification read; mark all of one's own read | 404; the other person's stay unread | P1 |
| API-NOTIF-003 | Sending a message | P4 | an admin writes to one person, to everyone, to an unknown person, without a title; a seller tries to | 201 with the number of people; 404; 422; 403 | P1 |
| API-NOTIF-004 | Admins hear about a new sign-up | P4 | somebody signs up | each admin has the notification "New sign-up" | P2 |
| API-REPORT-001 | A report gets an answer | P4 | a seller reports a problem; an admin closes it with an answer | 201; every admin is told; the report is open, then resolved; the answer is in the seller's notifications | P1 |
| API-REPORT-002 | Who may report and read reports | P4 | signed out; a message under 5 characters; a seller reads or closes reports; an unknown report | 401; 422; 403; 404 | P1 |
| API-REPORT-003 | Reports have a daily limit | P4 | send 11 reports in one day | 10 are saved; the 11th gets 429 | P2 |
| API-BASE-001 | Request id | P1 | any request; caller sends a safe id; an unsafe id | X-Request-ID present (>= 8 chars); safe id kept; unsafe id replaced with a clean one | P1 |
| API-BASE-002 | Error body format | P1 | unknown path; 401; 409; 422; route raising a named code | {code, detail, request_id}; codes not_found, not_signed_in, conflict, validation_error (detail list), the named code | P1 |
| API-BASE-003 | JSON log lines | P1 | format an access record with a request id | valid JSON with request_id, status, message | P1 |

## Schemathesis (property-based API fuzzing)
| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| API-FUZZ-001 | All operations, authenticated | P1 | `schemathesis run` against OpenAPI with auth hook, checks: not_a_server_error, status_code_conformance, content_type_conformance, response_schema_conformance | 0 failures; report saved | P1 |
| API-FUZZ-002 | Stateful links | P2 | OpenAPI links create->get->patch | 0 failures | P2 |
