# IT: integration test cases (PostgreSQL)

Real PostgreSQL (Docker locally, service container in CI). Each test runs in a transaction rolled back at the end
(nested savepoints for code that commits). Migrations applied once per session with `alembic upgrade head`.

| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| IT-DB-001 | Migrations from empty | P1 | empty DB -> upgrade head | succeeds; `alembic check` clean | P1 |
| IT-DB-002 | Migrations with data | P3 | load fixture dump of schema 0008 with 3 users, brands, products, ads -> upgrade head | all rows migrated; counts equal; workspace per user; ad v1 per ad | P1 |
| IT-DB-003 | Downgrade each revision | P3 | for each new revision: upgrade, downgrade -1, upgrade | succeeds; data preserved where documented | P1 |
| IT-DB-004 | Unique brand name race | P3 | two concurrent sessions insert "Rongdhonu" in one workspace | one commits, other IntegrityError -> service Conflict | P1 |
| IT-DB-005 | CHECK constraints | P3 | insert price -1; compare_at_price <= price; hex "red" | rejected by database | P1 |
| IT-DB-006 | Composite tenant FK | P3 | product with brand from another workspace | rejected by FK | P1 |
| IT-DB-007 | v_ad_state | P3 | versions with/without runs and approvals | states draft, needs_fix, verified, approved as specified | P1 |
| IT-DB-008 | updated_at trigger | P3 | raw SQL UPDATE | updated_at advances | P2 |
| IT-DB-009 | citext email | P3 | insert "A@x.co" and "a@x.co" | second rejected | P1 |
| IT-REPO-001 | No N+1 on ad list | P2 | 50 ads; repo list + DTO mapping with SQL counter | <= 3 statements | P1 |
| IT-REPO-002 | Tenant scoping | P3 | every repository method called with workspace B for A's ids | None/empty | P1 |
| IT-UOW-001 | Rollback on error | P2 | service raises after two writes | nothing persisted; no events published | P1 |
| IT-UOW-002 | Events after commit | P2 | AdService.approve | audit event exists only after commit | P1 |
| IT-JOB-001 | SKIP LOCKED claim | P2 | two workers claim from 10 jobs | each job claimed once | P1 |
| IT-JOB-002 | Crash recovery | P2 | job locked with stale heartbeat (> 5 min) | reclaimed and retried | P1 |
| IT-STOR-001 | S3 storage against moto | P1 | put/get/exists/delete | round trip; missing key None | P1 |
| IT-STOR-002 | File GC | P3 | referenced, unreferenced-old, unreferenced-new objects | only unreferenced-old deleted | P1 |
| IT-QUOTA-001 | Atomic consume | P3 | 20 parallel consumes, limit 5 | exactly 5 succeed | P1 |
| IT-RATE-001 | Bucket upsert | P2 | parallel hits | count exact | P2 |
| IT-OAUTH-001 | Fake IdP full exchange | P8 | real HTTP to local fake IdP (JWKS, token endpoint) | tokens verified; account created | P1 |
| IT-MAIL-001 | Mail provider adapter | P3 | Brevo/Mailjet adapter against a recorded HTTP mock (respx) | correct payload; errors mapped to MailError | P1 |
| IT-ADMIN-001 | Bootstrap admin from settings | P1 | run bootstrap with ADMIN settings; again; for an existing user; with missing/short settings | admin created; updated, not duplicated; existing user promoted; nothing done | P1 |
| IT-BKP-001 | Restore gives the same database | P3 | back up, restore into an empty database | same rows, indexes, views and bytes; a filled target or a damaged backup is refused | P1 |
| IT-BKP-002 | Backup retention | P3 | 90 nightly backups | 7 days and 4 weeks stay; nothing else in the bucket is touched | P1 |
| IT-DB-010 | Model rules | P1 | new ad; delete a product with ads; approve then change content_hash; delete an ad with reports; metadata | draft/en defaults; IntegrityError; approval_is_valid false after change and for unapproved; reports and checks deleted; core tables registered | P1 |
| IT-DB-011 | Contract | P3 | database at 0050 with one of everything -> head -> 0050 -> head; then with a password, version or words missing | only the listed columns and tables go; the downgrade gives the same schema; refused with nothing dropped | P1 |
| IT-DEMO-001 | Demo seed | P1 | run the seed; again; with an existing account; with an old public demo admin | three users and one suspended, no admin; nothing added; history present; account untouched; old admin switched off | P1 |
| IT-STOR-003 | Local storage writes atomically | P1 | LocalStorage.put | only the final file exists, no temp files | P1 |
| IT-STOR-004 | Copy to the bucket | P3 | copy twice; a damaged row; a wrong object in the bucket | copied once, verified, reported, nothing deleted | P1 |
| IT-WEB-001 | Serving the web app | P1 | with a build: page routes, assets, old addresses under /next/, server addresses that do not exist, repository files; without a build | index.html for page routes; missing asset 404; old addresses redirect to the same page of this site, keeping the query; the API wins and its unknown addresses are errors; other files are not served; no pages and no redirects without a build | P1 |

## INFRA: test infrastructure (P1-13)
Fixtures and fakes the other suites build on (`backend/tests/conftest.py`, `backend/tests/support/`).

| ID | Title | Phase | Steps | Expected | Pri |
|---|---|---|---|---|---|
| UT-INFRA-001 | Factories | P1 | build every model's factory twice with the same seed; persist one of each | valid instances of all 9 models; same seed gives the same values; rows pass the database constraints | P1 |
| IT-INFRA-002 | Per-test rollback | P1 | test A inserts a user through `db_session`; test B counts users | B sees 0 rows; works on PostgreSQL and SQLite | P1 |
| UT-INFRA-003 | Clock fixture | P1 | `clock` at 2026-01-01T00:00Z; shift 1 day | `datetime.now(UTC)` returns exactly those instants | P1 |
| UT-INFRA-004 | Scripted AI fake | P1 | replies [ok json, ProviderError]; call 3 times | ok, then ProviderError, then a clear "no reply left" failure; prompts recorded | P1 |
| IT-INFRA-005 | Mail sink | P1 | MAIL_SINK=file, APP_ENV=test: send mail; GET /test/mail/latest?to=; same GET with APP_ENV not test; production settings with MAIL_SINK | latest message for that address returned; 404 outside test; production refuses MAIL_SINK | P1 |
| UT-INFRA-006 | Fake DNS | P1 | configure MX, A, NXDOMAIN, timeout | answers as configured; unknown names are NXDOMAIN | P1 |
| IT-INFRA-007 | Fake identity provider | P1 | real local HTTP: JWKS; authorize (code + state redirect); token exchange | id_token verifies against the JWKS with iss, aud and nonce; a reused code is refused | P1 |
| UT-INFRA-008 | No network, seeded random | P1 | open a socket to an outside host from a backend test; read `random.random()` in two runs | pytest-socket refuses the connection (SocketConnectBlockedError); 127.0.0.1 still allowed; the same value each run | P1 |
