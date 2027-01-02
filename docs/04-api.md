# API

The HTTP API: conventions every route follows, the endpoints that exist, and the rules for new ones. The interactive
reference is `/docs` on a running API (OpenAPI, generated from the code); this page explains what `/docs` cannot.

## Conventions

**Base path.** Every route is under `/api/v1` except the health checks, which hosts and monitors probe at the root. The
prefix is one constant (`API_PREFIX` in `backend/app/main.py`), so a version 2 can sit beside it. Pages and scripts
take the API address without the prefix and add `/api/v1` themselves.

**Sign-in.** An httpOnly, `SameSite=Lax` cookie `adbanao_session` (14 days, or 7 days without use; `Secure` in production) holds a random
token; the database keeps only its SHA-256. Creating brands, products and ads and approving ads need a verified email
address. Admin routes need a session made on the admin sign-in page.

**Request id.** Every answer carries `X-Request-ID`. A safe id sent by the caller (8 to 64 letters, digits, `.`, `_`,
`-`) is kept; otherwise a new one is made. The same id is on every log line for the request and in every error body.

**One error format.**

```json
{"error": {"code": "conflict", "message": "An account with this email already exists.", "details": null, "request_id": "3f1c9a...",
           "words": {"code": "auth.email_taken", "values": {}}}}
```

`message` is for the person, `details` holds extra fields for the page (such as `issues` or `suggestion`) or null. Every error
has this body, also those of unknown addresses, the CSRF and size checks and bugs.

**Words.** `words` names the sentence, so that a page can say it in its own language: `code` and the `values` it mentions, or null for a
text without a code ([ADR 0063](adr/0063-a-sentence-of-the-server-has-a-code-and-values.md)). A value can be the words of another sentence. Programs decide by the error's `code`, not by these. `words` also stands beside each
problem in the `details` of a `validation_error`, each of the `issues`, photo `warnings`, a job's `error` and the answer to a forgotten password; a check has
`not_checked_words`, a notification `title_words` and `body_words` (null for what an admin wrote). Every code is in `tests/contract/messages.json`.

| `code` | Status | Meaning |
| --- | --- | --- |
| `not_signed_in` | 401 | No valid session |
| `forbidden` | 403 | Signed in, not allowed (also: admin area without an admin sign-in) |
| `csrf_failed`, `csrf_origin` | 403 | The CSRF token is missing or wrong; the request came from another site |
| `not_found` | 404 | Missing, or owned by someone else (never reveals which) |
| `conflict` | 409 | Clashes with the current state |
| `too_large` | 413 | The request body is over the limit (13 MB: the largest photo plus the form); refused before it is read |
| `validation_error` | 422 | The request does not match the schema; `details` is the list of problems, field by field |
| `rate_limited` | 429 | Too many tries, or today's AI backgrounds or suggested ads are used up; `Retry-After` says how many seconds to wait. Sign-in, sign-up, code, password reset, AI and preview routes are limited per address and per account ([ADR 0020](adr/0020-rate-limits-in-postgres.md)) |
| `unavailable` | 503 | A dependency (database, provider) is down |
| `internal_error` | 500 | A bug: generic message to the client, cause and stack trace only in the log |

Routes that name their own problem keep that name, for example `not_verified` and `not_approved` (409),
`not_an_image`, `missing_price`, `photo_not_checked`.

In code, services and routers raise the `AppError` classes in `backend/app/core/errors.py` (P2-03), never an HTTP
exception: `BadRequestError` 400, `UnauthorizedError` 401, `ForbiddenError` 403, `NotFoundError` 404, `ConflictError`
409, `PayloadTooLargeError` 413, `ValidationFailedError` 422 (`invalid_request`), `RateLimitedError` and
`QuotaExceededError` 429 (with `retry_after` for the Retry-After header), `UpstreamError` 502, `UnavailableError` 503.
`ConflictError("...", code="not_approved")` names its own code, and `details={...}` adds fields such as `issues`.

**Lists.** Every list takes `limit` (1 to 200) and `cursor`, and answers one page:

```json
{"items": [], "next_cursor": "MTI3"}
```

Send `next_cursor` back as `cursor` for the next page; it is null on the last one. Do not build or read a cursor: what is inside
may change. Rows added or archived in between never repeat or hide another row. Brands, products, audiences and briefs come in creation order,
everything else newest first. An unknown parameter (such as the old `offset`) or a cursor the API did not make answers 422.

| List | Default `limit` | Also takes or answers |
| --- | --- | --- |
| `GET /brands` | 50 | `include_archived` |
| `GET /products` | 50 | `brand_id`, `include_archived` |
| `GET /audiences` | 50 | `include_archived` |
| `GET /briefs` | 50 | `product_id`, `include_archived` |
| `GET /ads` | 50 | `product_id`, `status` (`draft`, `needs_fix`, `verified`, `approved`) |
| `GET /notifications` | 30 | answers `unread`, counted over all pages |
| `GET /admin/reports` | 100 | `status` (`open`, `resolved`, `all`); answers `open`, counted over all pages |
| `GET /admin/notifications/sent` | 30 | |

Exception ([ADR 0023](adr/0023-api-conventions-envelope-cursors-snapshot.md)): `GET /admin/users` and `GET /admin/activity` keep
`page` and `per_page` and answer `total`, because those tables show numbered pages.

**Contract file.** `tests/contract/openapi.json` is the reviewed OpenAPI document. A test fails when the API no longer matches it
(LINT-API-014). After an intended change run `make openapi` and commit the file, so the reviewer sees what changed. Every route
names its `operation_id` (snake_case, unique); the generated web client uses these names, so do not rename them lightly.

**Validation.** Pydantic models; unknown fields are rejected. Prices are sent and returned as strings with two decimals
(`"285.00"`).

## Endpoints

| Group | Endpoints |
| --- | --- |
| Health | `GET /health`, `GET /health/ready` (database, file storage and text shaping, each `ok`, `down` or `missing`; 503 `not_ready` when the database or the storage is down), `GET /health/db` (503 without connection details when down), `GET /health/providers` (which AI services have a key and which model; nothing is called, no key shown) |
| Auth | `POST /auth/signup` (201 account made; 202 with email set up: a code was emailed and no account exists yet), `POST /auth/signup/verify` (the code creates the account), `POST /auth/signup/resend`, `POST /auth/login`, `POST /auth/admin-login`, `POST /auth/logout`, `POST /auth/email/send`, `POST /auth/email/verify` |
| Me | `GET`/`PATCH /users/me`, `POST`/`GET`/`DELETE /users/me/avatar`, `POST /users/me/password`, `GET /users/me/export` (backup ZIP), `POST /users/me/import` (add a backup's work, ads come back as drafts), `POST /users/me/delete` (password required; 409 for the only active admin) |
| Notifications | `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all` (own notices only) |
| Reports | `POST /reports` (a problem report; 10 a day) |
| Brands | `POST`/`GET /brands`, `GET`/`PATCH /brands/{id}`, `POST /brands/{id}/archive`, `/restore`, `GET`/`POST /brands/{id}/logo`, `GET /brands/{id}/logo/colors` and `POST /brands/logo-colors` (up to 5 colours of the saved logo, or of a file that is not stored) |
| Products | `POST`/`GET /products`, `GET`/`PATCH /products/{id}`, archive, restore, `POST /products/{id}/image`, `GET /products/{id}/photo` (`direct=true`: the bytes instead of a link to the bucket), `POST`/`GET /products/{id}/cutout` (form fields `file`, a picture whose clear parts are the background, and `photo_sha256`; only its outline is used; 409 when the photo was replaced; [ADR 0055](adr/0055-the-browser-finds-the-outline-the-server-cuts.md)), `GET /products/{id}/readiness`, `POST /products/{id}/generate-copy` |
| Audiences | `POST`/`GET /audiences`, `GET`/`PATCH /audiences/{id}`, `POST /audiences/{id}/archive`, `/restore` |
| Briefs | `POST`/`GET /briefs`, `GET`/`PATCH /briefs/{id}`, `POST /briefs/{id}/archive`, `/restore`; `POST /briefs/draft` (fills in the form from free words and stores nothing; answers `inferred_fields` and at most two `questions`) |
| Suggested ads | `POST /briefs/{id}/variants` (plans and draws three; best with `Prefer: respond-async`), `GET /briefs/{id}/variants` (the newest set with the reasons, or null; kept for 24 hours), `GET /designs/{id}/variants/{number}/image`, `POST /designs/{id}/variants/{number}/pick` (makes a draft ad of it; the same pick again gives the same ad) |
| Ads | `POST /products/{id}/ads`, `GET /ads`, `GET`/`PATCH /ads/{id}` (`cutout`: show the product without its background), `GET /ads/{id}/image`, `POST /ads/{id}/rewrite` |
| Render | `GET /render/spec` (sizes, the arrangement of older ads and those of suggested ads with their slots in percent, colour sets, backgrounds, fonts, limits; no sign-in; `ETag` and 304), `GET /render/background?key=` (a small copy, for choosing), `POST /render/preview` (`ad_id` and the changes of `PATCH /ads/{id}`: a PNG of at most 600 pixels, nothing is stored; 150 in 5 minutes per person) ([ADR 0041](adr/0041-render-spec-and-server-previews.md)) |
| AI background | `GET /ai/backgrounds` (moods), `POST /ads/{id}/ai-background`, `GET /ads/{id}/background` |
| Jobs | `GET /jobs/{id}`: `status`, then `result` (`ad_id` and `content_hash`, or `design_id` for suggested ads) or `error` (`status`, `code`, `message`, `details`, as the request would have answered). Made by sending `Prefer: respond-async` with `POST /products/{id}/ads`, `PATCH /ads/{id}`, `POST /ads/{id}/rewrite` or `POST /ads/{id}/ai-background`: the answer is then 202 `{job_id, status}`. Without that header they answer with the ad, as before |
| Checks and approval | `POST /ads/{id}/verify`, `POST /ads/{id}/fix` (`{rules?}` or no body: repairs the problems of all or the named rules; answers `{ad, verification, fixed}`; a repaired ad is a new version without approval, and none is made when nothing helps; AI limit, verified email; [ADR 0059](adr/0059-repairs-are-tried-on-a-copy.md)), `GET /ads/{id}/verification` (each check has its `module`, `rule`, `result`, `blocking` (else it is advice), `fixable` (`POST /ads/{id}/fix` can try it), the English `message`, and a `code` with `values` to say it in another language), `GET /ads/{id}/words` and `POST /ads/{id}/versions/{version_no}/findings` (a browser reads the words back: first where they are, `{version_no, words: [{piece, languages, left, top, width, height}]}` in percent, then what it read, `{words: [{piece, text}]}`; the server compares and adds its advice to the latest check; 409 when the version is not the current one or was not checked; [ADR 0060](adr/0060-the-browser-reads-the-server-judges.md)), `POST /ads/{id}/approve` (409 `not_verified` unless the latest check run is current and verified; `details.rules` names the rules that stop it, and is empty when this version was not checked), `GET /ads/{id}/download` (409 `not_approved` unless the current version is approved) |
| Ad history | `GET /ads/{id}/versions` (cursor pages, newest first: `version_no`, `headline`, `size`, `copy_source`, `current`, `approved`, `approved_at`, `created_at`), `GET /ads/{id}/versions/{version_no}/image` (the picture of that version; `direct=true`: the bytes instead of a link to the bucket), `POST /ads/{id}/versions/{version_no}/revert` (copies it into a new version, a draft; 404 unknown version, 409 when it is the current one) |
| Admin | `GET /admin/session` (204 when this session may use the console, else 401 or 403), `GET /admin/overview`, `GET /admin/users`, `GET`/`PATCH /admin/users/{id}`, `POST /admin/users/{id}/sign-out`, `GET /admin/activity`, `GET /admin/export/users.csv`, `GET /admin/export/activity.csv`, `POST /admin/notifications` (to one user or all), `GET /admin/notifications/sent`, `GET /admin/reports?status=`, `POST /admin/reports/{id}/resolve` |

All paths above except health are under `/api/v1`. Every query on business data is filtered by the workspace of the request;
an id from another workspace answers 404.

**Workspace:** the header `X-Workspace` names it by public id. Without it the person's only workspace is used; who belongs to
several gets 400 `workspace_required`. A workspace the person does not belong to is a 404. Owners and editors may change things;
a viewer gets 403 on everything but `GET` ([ADR 0026](adr/0026-workspace-roles-and-triggers.md)). The header is not in the OpenAPI
document yet, because nobody can join a second workspace yet.

## Rules for new routes

- A router parses the request, calls one service method and maps the result: 5 to 15 lines (target after P2-05).
- No SQL or business rules in routers; no HTTP types in services.
- Long AI work can be asked for as a job (`Prefer: respond-async`) and polled ([ADR 0012](adr/0012-postgres-job-queue.md),
  [ADR 0019](adr/0019-jobs-on-request-and-final-refusals.md)); such a request returns in under 300 ms.
- Lists use `CursorQuery` and `CursorPage` (`backend/app/schemas/pagination.py`); approve and download are safe to repeat.
- Every new error case gets a stable `code`.
- Request and response schemas are the contract for the generated web client: change them on purpose, with tests
  and `make openapi`.
- What a person can read is made with `say("code", ...)` from `backend/app/domain/sentences.py`; then run `make messages` and add the Bangla and English
  text to `web/src/shared/i18n/locales/server.*.ts`. The tests name what is missing.
- Every route sets an `operation_id`.

## Logs

One line per event, with the request id; one access line per request with method, path (no query string, which can
hold private values), status and time. `LOG_LEVEL` (default `INFO`) and `LOG_JSON` (`true` online, one JSON object per
line). Secrets and personal data never go into logs.

## AI settings

Model names are settings because providers retire models. `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite` and
`GROQ_MODEL` to `openai/gpt-oss-120b` (Groq's named replacement for `llama-3.3-70b-versatile`, shut down 2026-08-16).
The order of the services and their daily budgets are settings too (`AI_COPY_CHAIN`, `AI_GROQ_DAILY_BUDGET`, ...).
Without a working provider the words come from the built-in template (source `basic`). Details in
[05-ai-engine.md](05-ai-engine.md).

The admin console's behaviour (who is an admin, what each control does, safeguards) is in
[07-operations.md](07-operations.md#admin-console) and [10-security-and-privacy.md](10-security-and-privacy.md#admin-access).
