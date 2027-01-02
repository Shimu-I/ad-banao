# PM: Postman collection test cases

Files: `tests/postman/AdBanao.postman_collection.json`, environments `local`, `ci`, `live` (live uses the smoke account and only the
"Smoke" folder). Runner: `newman run ... -e ci --reporters cli,junit,htmlextra`. Collection variables are set by tests
(cookie jar on, `csrf_token` captured from cookie and sent as `X-CSRF-Token`). Every request has tests for: status, JSON schema
(tv4/ajv schema embedded per response type), response time < 2,000 ms, and `X-Request-ID` present.

Folders run in order; each folder is self-contained (creates its own user with `{{$timestamp}}` email in local/ci).

| ID | Folder / request | Phase | Pre-request | Tests (expected) | Pri |
|---|---|---|---|---|---|
| PM-AUTH-001 | Auth / Sign up | P0* | generate email `pm+{{$timestamp}}@adbanao.test` | 201; cookie set; schema UserRead; `needs_email_verification` false (mail is off on this stack) | P1 |
| PM-AUTH-002 | Auth / Me | P0* | - | 200; email equals variable | P1 |
| PM-AUTH-003 | Auth / Sign in wrong password | P1 | - | 401; body has no stack trace or SQL | P1 |
| PM-AUTH-004 | Auth / Verify email (test sink) | P3 | GET /test/mail/latest (test env only) to read code; send the code; GET /users/me | 200 with the code; 201, the account is made; 200 with `needs_email_verification` false | P1 |
| PM-AUTH-005 | Auth / Sign out then Me | P1 | - | 204 then 401 | P1 |
| PM-CAT-001 | Catalogue / Create brand | P0* | - | 201; save brand_id | P1 |
| PM-CAT-002 | Catalogue / Duplicate brand | P1 | same name | 409 | P1 |
| PM-CAT-003 | Catalogue / Create product | P0* | brand_id | 201; price "285.00"; save product_id | P1 |
| PM-CAT-004 | Catalogue / Invalid product | P1 | price -1 | 422; error code present | P1 |
| PM-CAT-005 | Catalogue / Upload photo | P0* | form-data file `fixtures/product-800.jpg` | 200; warnings array | P1 |
| PM-CAT-006 | Catalogue / Readiness | P1 | - | can_render true | P1 |
| PM-AD-001 | Ads / Create ad | P0* | - | 201 (or 202 + poll after P2-08); save ad_id; status draft | P1 |
| PM-AD-002 | Ads / Get image | P0* | - | 200; Content-Type image/png; body length > 10,000 | P1 |
| PM-AD-003 | Ads / Edit headline | P1 | - | 200; headline updated; approved false | P1 |
| PM-AD-004 | Ads / Verify | P0* | - | 200; result verified; 11 checks | P1 |
| PM-AD-005 | Ads / Approve | P0* | - | 200; approved true | P1 |
| PM-AD-006 | Ads / Download | P0* | - | 200; Content-Disposition attachment | P1 |
| PM-AD-007 | Ads / Edit then download | P0* | - | edit 200; download 409 not_approved | P1 |
| PM-SEC-001 | Security / Other user's ad | P1 | sign in as second user | GET /ads/{{ad_id}} 404 | P1 |
| PM-SEC-002 | Security / No cookie | P1 | clear cookies | protected routes 401 | P1 |
| PM-SEC-003 | Security / Headers | P2 | any request | CSP, X-Content-Type-Options nosniff, Referrer-Policy, X-Frame-Options/frame-ancestors present | P1 |
| PM-SEC-004 | Security / CSRF | P2 | POST without X-CSRF-Token | 403 csrf_failed | P1 |
| PM-ADMIN-001 | Admin / Overview | P1 | admin-login with secret word | 200; schema Overview | P2 |
| PM-SMOKE-001 | Smoke / Health | P0* | - | /health 200 within 60 s (wake) | P1 |
| PM-SMOKE-002 | Smoke / Sign in smoke account and list ads | P1 | live env | 200 | P1 |

Evaluator view: import the collection and `local` environment into Postman, run the collection runner; or `make demo-tests`.
