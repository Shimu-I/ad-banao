# Operations

How to run AdBanao on your computer, look after the database, use the admin console, deploy it, and what it costs.

## Run it locally

You need Python 3.12, Docker (for PostgreSQL) and Git; Node 24+ only to work on the React app. Run every command in
the project folder (the one with `Makefile`, `backend` and `web`).

| Step | Linux / macOS | Windows (PowerShell) |
| --- | --- | --- |
| Once: virtual environment, packages, `.env` | `./apply-fix.sh` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then `.\apply-fix.ps1` |
| Every day: start everything | `./start-adbanao.sh` | `.\start-adbanao.ps1` |
| The same with a double click (Linux): starts Docker too and opens the browser | `run-adbanao.sh` | - |
| Stop | `Ctrl+C`, or `./stop-adbanao.sh` | `Ctrl+C`, or `.\stop-adbanao.ps1` |
| No Docker: SQLite quick start | `./apply-fix.sh --sqlite` | `.\apply-fix.ps1 -Sqlite` |

The start script frees port 8000, builds the app once (needs Node.js), starts PostgreSQL, runs migrations, makes the
local admin and starts the API, which serves the app as well. After a `git pull`, run it again (and `apply-fix` first if `backend/requirements.txt` changed).

| What | Address |
| --- | --- |
| App | http://127.0.0.1:8000/ (use `127.0.0.1`, not `localhost`) |
| React app in development | `cd web && npm run dev`, then http://localhost:5174/ |
| API reference | http://127.0.0.1:8000/docs |
| Admin sign-in | http://127.0.0.1:8000/admin-login |

The first start writes a local admin email, password and secret word into `.env` (`ADBANAO_ADMIN_EMAIL`,
`ADBANAO_ADMIN_PASSWORD`, `ADBANAO_ADMIN_SECRET`); `.env` is never committed. The start script refuses to make this
admin when `APP_ENV=production`. Demo users: [35-demo-accounts.md](archive/35-demo-accounts.md) (`make seed` with the API
running).

Everyday commands (Linux; on Windows use `.venv\Scripts\python -m ...`):

| Command | Does |
| --- | --- |
| `make run` | API only, with reload |
| `make test` / `make test-pg` | Backend tests on SQLite / on PostgreSQL in Docker |
| `make lint` | Ruff, format check, mypy strict, import contracts |
| `make coverage` | Tests with the coverage gates |
| `make migrate` | Upgrade the database |
| `make db-viewer` | Adminer on http://localhost:8080 (server `db`, user, password and database `adbanao`) |
| `make lock` | Recompile `backend/requirements*.txt` after editing a `.in` file |
| `make demo-tests` | The evaluator run: unit, API, Newman, Selenium, then `reports/index.html` |
| `make evidence` | Every suite, then the evidence site `reports/site/index.html` (opens offline; `make evidence-tools` once) |

| Problem | Fix |
| --- | --- |
| `Cannot reach the server` | Use `http://127.0.0.1:8000` and keep the start script's terminal open |
| `Docker could not start the database` | Start Docker Desktop (or `sudo systemctl start docker`), then start again |
| Signed in but back on the login page | Private window or `Ctrl+Shift+R` (an old page is cached) |
| Admin sign-in says incorrect | Retype all three fields by hand; the start script recreates the admin |
| `Running scripts is disabled` (Windows) | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `Permission denied` on a `.sh` (Linux, ZIP download) | `chmod +x *.sh` or `bash apply-fix.sh` |
| API will not start | Read `.run-logs/api.log` (Windows: `.run-logs\api.err`) |

Never run `docker compose down -v`: it deletes the local database. Longer step-by-step guides are in the archive:
[26-run-adbanao.md](archive/26-run-adbanao.md), [36-run-locally-and-check-the-database.md](archive/36-run-locally-and-check-the-database.md),
[16-linux-setup.md](archive/16-linux-setup.md). The one-command check of a fresh machine is
[20-test-on-your-pc.md](archive/20-test-on-your-pc.md).

## Admin console

Admins sign in on their own page with email, password and a secret word; only a session made there opens `/admin`.

| How someone becomes admin | Where it works |
| --- | --- |
| `ADMIN_BOOTSTRAP_EMAIL`, `ADMIN_BOOTSTRAP_PASSWORD`, `ADMIN_BOOTSTRAP_SECRET_WORD` (host settings) | Anywhere, at start-up |
| `ADMIN_EMAILS=email=secretword,...` in `.env` | Development and tests only; ignored in production |
| `make admin EMAIL=...` (`python -m app.cli make-admin`, asks for the secret word) | Everywhere; the person must have signed up |
| Another admin, from the Users panel | Everywhere; the new admin has no secret word until the server owner runs `make admin` |

`make admin-secret EMAIL=...` sets a new secret word. Controls: suspend and reactivate (ends sessions at once, keeps
data), make or remove admin, sign out everywhere, users and activity as CSV (current filters, up to 50,000 rows). Every
control is logged with the admin's name. Safeguards and the security side: [10-security-and-privacy.md](10-security-and-privacy.md#admin-access).
The full description is in the archive: [22-admin.md](archive/22-admin.md).

## Deploy

One Docker image (`backend/Dockerfile`: builds the React app, then the API image) runs on Render's free plan,
described in `render.yaml`, with PostgreSQL on Supabase's free plan, both in Singapore. Render deploys the branch
`step-01-repo-setup` after its CI checks pass (`autoDeployTrigger: checksPass`). Until go-live (P8, ADR 0013) work is
local first: nothing is pushed to that branch.

Settings online (secret values are typed into Render, never committed):

| Variable | Meaning |
| --- | --- |
| `APP_ENV` | `production` (set by the image): secure cookie, no bootstrap from `ADMIN_EMAILS`, tables only by migrations |
| `DATABASE_URL` | The Supabase connection string |
| `FRONTEND_ORIGIN` | The service's own `https://` address; the links in confirmation and reset emails begin with it |
| `STORAGE_BACKEND` | `database` (photos in PostgreSQL) or `s3` with `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_ENDPOINT_URL`, `S3_REGION`; never `local` online, and not `database` once `S3_BUCKET` is set ([below](#moving-the-photos-to-a-bucket)) |
| `STORAGE_GC_DELETE` | `true` lets the daily clean-up delete unused pictures; default `false`, it only logs them ([below](#unused-pictures)) |
| `AI_LIBRARY_FILL` | `false` stops the nightly painting of backgrounds; default `true`, and it needs the Cloudflare keys ([below](#library-of-backgrounds)) |
| `AI_VARIANTS_DAILY_LIMIT` | How many sets of three suggested ads a person gets a day; default `20` |
| `VITE_FEATURE_CUTOUT` | Read when the web app is built, not by the server: `true` (default) shows "Remove background"; any other value hides it, and nothing is downloaded for it |
| `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CLOUDFLARE_*`, mail keys | Optional features; the app works without them. Mail: [below](#sending-email) |
| `APP_CLIENT_IP_HEADER` | The header in which the host's proxy writes the visitor's address, used by the rate limits. Check at go-live that a made-up value is overwritten (Render sits behind Cloudflare, whose header is `CF-Connecting-IP`); empty = the first `X-Forwarded-For` entry |
| `SENTRY_DSN` | Optional: where error reports go (a free Sentry project). Empty = none. What is sent: [10-security-and-privacy.md](10-security-and-privacy.md#privacy) |
| `LOG_JSON`, `LOG_LEVEL`, `PORT`, `WEB_CONCURRENCY`, `RUN_MIGRATIONS` | Logging and process settings |

Settings are grouped by concern in `backend/app/core/config.py` (P2-02): `APP_*`, `DATABASE_*`, `STORAGE_*`, `AI_*`,
`MAIL_*` and `AUTH_*`. The names in this table still work. Each also has a prefixed name (`STORAGE_UPLOAD_DIR`,
`AI_GEMINI_API_KEY`, `AUTH_COOKIE_DOMAIN`, ...), and when both are set the prefixed one wins.

With `APP_ENV=production` the API refuses to start, and says why, if `FRONTEND_ORIGIN` is not `https://`,
`DATABASE_URL` is not PostgreSQL or still has the development password, storage is `local` (or `s3` without its
settings, or `database` with `S3_BUCKET` set), `ADMIN_EMAILS` is set, or `APP_RATE_LIMITS` is off. The container runs `alembic upgrade head` before serving; set
`RUN_MIGRATIONS=false` when several copies start at once and migrate as a separate step.

The free plan sleeps after 15 minutes idle; the first visit then takes about a minute. The first-deployment walkthrough
and the image details are in the archive: [30-first-deployment.md](archive/30-first-deployment.md),
[29-deploying-the-api.md](archive/29-deploying-the-api.md), [27-production-plan.md](archive/27-production-plan.md).

## Sending email

Sign-up codes and password resets are sent from a Gmail account that the team owns and keeps for this only. Everyone who runs the site needs
a way back into it: note the recovery address, and turn on 2-step verification. The app tries every way that is set up, in this order,
until one works; the reason of each failure is in the log line "Could not send the ...".

| Way | Settings | Works on Render free |
| --- | --- | --- |
| 1. Gmail through a Google Apps Script | `GMAIL_SCRIPT_URL`, `GMAIL_SCRIPT_SECRET` | yes; about 100 emails a day |
| 2. Gmail SMTP with an app password | `SMTP_USERNAME`, `SMTP_PASSWORD` | no, its SMTP ports are blocked; for your own computer |
| 3. Mailjet | `MAILJET_API_KEY`, `MAILJET_SECRET_KEY`, `MAIL_FROM_EMAIL` | yes, with a domain of our own |
| 4. Brevo | `BREVO_API_KEY`, `MAIL_FROM_EMAIL` | yes, with a domain of our own |

Setup, step by step: [mail/gmail-apps-script.md](mail/gmail-apps-script.md). With none set, email is off and sign-up makes the account at
once, unconfirmed; never leave it so online.

### Why the fallbacks need a domain of our own

Mail services check that the domain in the From line is the one that sent the message: SPF lists the servers that may send for a domain,
DKIM signs the message, and DMARC says what to do when neither matches the From line.

- **Ways 1 and 2 pass.** The message leaves from Gmail itself, so Google's SPF and DKIM match `gmail.com`. There is nothing to set up,
  and nothing we can: the DNS of `gmail.com` is Google's.
- **Ways 3 and 4 do not, with a Gmail address in `MAIL_FROM_EMAIL`.** The message leaves from Mailjet or Brevo, which cannot sign for
  `gmail.com`. Brevo [replaces such a sender](https://help.brevo.com/hc/en-us/articles/14925263522578) with an address of its own, and Mailjet
  [advises against it](https://documentation.mailjet.com/hc/en-us/articles/19308800104091). Google's DMARC policy only asks for reports today
  (`p=none`, looked up on 2026-12-26), so the mail may arrive, often in Spam. A `yahoo.com` sender is refused outright (`p=reject`).

So a fallback is worth setting up only with a domain: add it in Mailjet or Brevo, copy the SPF and DKIM records they show into its DNS, add
a TXT record `_dmarc` with `v=DMARC1; p=none; rua=mailto:<our address>`, and set `MAIL_FROM_EMAIL` to an address on that domain. The project has no
domain (free resources only), so today the Apps Script is the only way online: when its daily allowance is used up, sign-up answers 502
until the next day.

## Backups

- **Each person** can download a backup of their own brands, products, ads and pictures and import it again (Profile → Your data and account, [features/account-data.md](features/account-data.md)).
- **The whole database** is backed up by `make backup` and brought back by `make restore` ([ADR 0036](adr/0036-database-backups.md)). The
  nightly run on GitHub is written (`backup.yml`) but switched off until go-live (P8-11). Pictures in a bucket are not part of a backup.

Settings come from the environment only, not from `.env`:

| Variable | Meaning |
| --- | --- |
| `DATABASE_URL` | What to back up |
| `RESTORE_DATABASE_URL` | An **empty** database to restore into; one with anything in it is refused |
| `BACKUP_S3_BUCKET`, `BACKUP_S3_ENDPOINT_URL`, `BACKUP_S3_ACCESS_KEY_ID`, `BACKUP_S3_SECRET_ACCESS_KEY`, `BACKUP_S3_REGION` | A private bucket for backups only, best in another free project than the one it protects |
| `BACKUP_DIR` | A folder on this computer instead of the bucket. Keep it out of the repository: a backup holds everybody's data |

`pg_dump` and `pg_restore` must be at least as new as the server, and `pg_restore` as new as the `pg_dump` that made the backup.
`python scripts/backup_db.py list` shows the backups; `make restore NAME=20261226T172120Z` takes that one instead of the newest. Each backup
deletes what is too old: the newest of 7 days and of 4 weeks before those stay.

**When the database is lost:** make an empty one, run `make restore` with its address in `RESTORE_DATABASE_URL`, start the app on it, look at
`/health/ready` and sign in, then change `DATABASE_URL` on the host. What was written after the last backup is gone.

**The revisions 0051 to 0053 delete columns and tables for good** ([ADR 0037](adr/0037-dropping-the-old-columns.md)), so make a backup right before a
deploy that runs them. They stop with a message, and the database stays as it was, when a password or the words of an ad exist only in what they would
delete. Going back to older code takes two steps: `alembic downgrade` to the last revision that code knows, with the newer code, then the older code. What
the ADR lists as gone is only in the backup.

**Before the photos have left the database** (P8-18) use `BACKUP_DIR`: a free Supabase bucket takes files up to 50 MB, and a dump with the photos can be larger.

**Switching the nightly run on (P8-11):** add the five `BACKUP_S3_*` values and `BACKUP_DATABASE_URL` as repository secrets, then the repository
variable `BACKUP_ENABLED` = `true`, and start it once by hand. The address must be Supabase's *session pooler* (port 5432), because GitHub's machines
have no IPv6. A failed run turns red and GitHub emails the owner. GitHub stops schedules after 60 days without a commit in a public repository.

Restore drills:

| Date | What | Backup | Restore | Result |
| --- | --- | --- | --- | --- |
| 2026-12-26 | Local PostgreSQL 18 to an empty one, through the S3 test server (moto): 30 sellers, 150 ads, 300 pictures in the database, 166 MB | 4.5 s, 168 MB | 2.0 s | All 39 tables had the same 3253 rows; the schema matches the models; the app started on the copy, a seller signed in and their 5 ad pictures were byte for byte the same |

## Unused pictures

A photo or logo that was replaced is marked as deleted when nothing shows it any more. Every version of an ad counts, so a photo that an ad
once showed stays as long as the ad.

Once a day the server looks for pictures that nothing uses: bytes older than a day without a row in `files`, and files marked as deleted
more than 7 days ago ([ADR 0029](adr/0029-file-clean-up.md)). It logs one line, for example
`file clean-up: deleted=False rows=0 objects=3 bytes=812345 objects_seen=240`, and deletes nothing until `STORAGE_GC_DELETE=true`.

1. Read the numbers for a few days. `objects` should be a small part of `objects_seen`. If it is nearly all of them, the server is connected to
   the wrong database or folder: do not switch deleting on.
2. Set `STORAGE_GC_DELETE=true` and restart. Deleted pictures cannot be brought back.

By hand, from `backend/`: `python -m app.cli clean-files` counts, `python -m app.cli clean-files --delete` deletes. Never delete where several databases share
one upload folder or bucket: each knows only its own pictures. With `s3` the key needs permission to list the bucket.

## Library of backgrounds

With Cloudflare keys, the server paints backgrounds for all ads between 20:00 UTC and midnight, with what is left of the day's free allowance
([ADR 0053](adr/0053-nightly-library-of-backgrounds.md)). It logs one line a night, for example `background library: painted=48 kept=41 stopped=budget`.

- `stopped` says why it ended: `full`, `budget`, `time` (midnight UTC), `person` (somebody's job waited) or `failed` (the line before says what).
- `AI_LIBRARY_FILL=false` switches it off. Do that on every server but one when several share a Cloudflare account.
- To take a picture out: `UPDATE files SET deleted_at = now() WHERE storage_key = 'backgrounds/<name>' AND kind = 'background_library';`. New ads no longer get it, ads that show it keep
  it, and a new picture takes its place.
- After an update that asks more about a painting (P6-11), the older pictures are looked at again first, one call each. Until then ads do not get them.

## Moving the photos to a bucket

The live site keeps its photos in the database. `copy-files` copies them to an S3 bucket; how they are shown from there is
[ADR 0035](adr/0035-signed-picture-links.md). The order at go-live (P8-06; rehearsed first in P8-05):

1. Make a private bucket and an access key that may list, read, write and delete in it. For Supabase, `S3_ENDPOINT_URL` is
   `https://<project ref>.storage.supabase.co/storage/v1/s3` and `S3_REGION` the project's region.
2. After the migrations, from `backend/` on your own computer, with `DATABASE_URL` and the `S3_*` settings of production: `python -m app.cli copy-files`.
   It checks every copy, deletes nothing, and ends with exit code 1 and the keys when a picture could not be copied.
3. On the host set the `S3_*` settings and `STORAGE_BACKEND=s3` in one step, then open a page with photos.
4. Run `copy-files` again, for photos uploaded between steps 2 and 3. "Copied 0 pictures" means nothing was left behind.

To go back, set `STORAGE_BACKEND=database` and empty `S3_BUCKET`. Photos uploaded to the bucket meanwhile are then missing.

To try it locally: `make s3-test-server`, then the settings it prints as `S3_*` with `S3_REGION=us-east-1`.

## Keeping the free server awake

Render's free service sleeps after about 15 minutes idle. The GitHub workflow `keep-warm.yml` asks `/health` and `/health/db` every 10 minutes, so the first visit does not wait about a minute and the free Supabase database (which pauses after a week without use) keeps being used. Neither is a guarantee: a platform change can bring the sleep back.

The workflow `exception-watch.yml` runs every Monday and looks on PyPI for a fix for the two open security exceptions (Pillow, and wcmatch through Semgrep). It turns red, and GitHub emails the owner, when a fix is possible; then upgrade and delete the row in `docs/testing/security.md`.

## The list of disposable email domains

The workflow `blocklist.yml` runs every Monday (`make blocklist`) and opens a pull request when the list of temporary mail domains changed.
Close and reopen that pull request to start its checks, because GitHub starts none for a pull request made by a workflow; then merge it.
While one is open, no second one is made. The run turns red when the new list names a common provider or a whole country's domains, holds
something that is no domain, or lost more than a tenth of its entries: look at the list upstream before doing anything.

It needs one repository setting: Settings > Actions > General > "Allow GitHub Actions to create and approve pull requests". It starts once
the workflow file is on the default branch.

When a real address was refused, add its domain to `backend/app/data/disposable_email_allowlist.conf`.

## Health checks and logs

| Address | Says |
| --- | --- |
| `/health` | The process is up. Asks nothing else; Render's health check and the container use it |
| `/health/ready` | 200 when the database and the file storage answer, else 503 with the state of each part. For an uptime monitor. `text_shaping` is about Raqm, which joins Bangla letters: without it production is not ready (`down`), other environments only report `missing` |
| `/health/db` | Only the database |

Do not point Render's health check at `/health/ready`: a short database outage would then restart a healthy server.
With `STORAGE_BACKEND=s3` the check asks for the bucket itself (HeadBucket), so the key needs permission to list the bucket.
Connecting to the database gives up after 10 seconds; `?connect_timeout=5` in `DATABASE_URL` sets another limit.

Each request writes one line: method, path (never the query string), status, duration and user id. With `LOG_JSON=true` the
line also has them as fields, plus `user_public_id` and `route` (`/api/v1/ads/{ad_id}`) for grouping. When someone
quotes a request id, search the log for it: the access line and any traceback carry it, and so does the `request_id` tag of a Sentry report.

## Costs

Everything runs on free tiers with no card: Render, Supabase, GitHub Actions, the Gemini, Groq and Cloudflare Workers AI
free allowances, free mail (your own Gmail through a Google Apps Script, see docs/mail/gmail-apps-script.md; Mailjet or Brevo as fallbacks). Limits that follow from this: services sleep when idle, AI calls are rate
limited, and free AI providers may use submitted data. Paid upgrades (always-on hosting, paid AI, cloud OCR) are not
planned; the old cost survey is in [12-deployment-and-costs.md](archive/12-deployment-and-costs.md).
