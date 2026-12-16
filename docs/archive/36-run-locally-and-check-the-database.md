# Run AdBanao locally and check the database (Windows)

Commands for PowerShell, run from the project folder (`ad-banao`). Every command here was tried on a Windows 11 laptop.
For first-time setup on any system, and for Linux commands, see [26-run-adbanao.md](26-run-adbanao.md).

**Jump to:** [Before the first start](#1-before-the-first-start) · [Start](#2-start-the-app) · [Stop](#3-stop) ·
[See the data](#4-see-whats-in-the-database) · [Schema changes](#5-schema-changes-migrations) ·
[Reset](#6-start-again-with-an-empty-database) · [Problems](#7-problems)

---

## 1. Before the first start

1. Install **Docker Desktop** and open it. The database runs inside it.
2. Run the setup once: `.\apply-fix.ps1`. It creates `.venv` and `.env`.
3. Add your AI keys to **`.env`**. Never add them to `.env.example`, because git tracks that file:
   ```
   GEMINI_API_KEY=...
   GROQ_API_KEY=...
   ```
   Without keys the app still works: it writes plain template text instead of AI text.
4. **Is port 5432 already used?** This happens when PostgreSQL is installed on Windows itself. Check with:
   ```powershell
   Get-NetTCPConnection -State Listen -LocalPort 5432 -ErrorAction SilentlyContinue
   ```
   If that prints a line, move the Docker database to port 5433 by setting these two lines in `.env`:
   ```
   DATABASE_URL=postgresql://adbanao:adbanao@127.0.0.1:5433/adbanao?connect_timeout=5
   DB_PORT=5433
   ```
   Keep `?connect_timeout=5` on Windows. Without it, the start script can wait about 4 minutes before it notices the
   database is not running yet.

## 2. Start the app

```powershell
.\start-adbanao.ps1
```

The script does the following:
- frees ports 8000 and 5173 (only from old AdBanao servers);
- starts the database container if it is not running;
- applies database migrations;
- makes sure the admin account exists;
- starts the API and the pages.

Keep the window open. Then use these links. Type `127.0.0.1`, never `localhost`:

| What | Link |
|---|---|
| App | http://127.0.0.1:5173/ |
| Admin sign-in | http://127.0.0.1:5173/admin-login.html (email, password and secret word are in `.env`: `ADBANAO_ADMIN_*`) |
| API health | http://127.0.0.1:8000/health |
| API docs (try every endpoint) | http://127.0.0.1:8000/docs |

**Demo users.** Run this in a second window while the app is running:
```powershell
.venv\Scripts\python scripts\seed_demo.py
```
It creates rina@, karim@, nusrat@ and admin@demo.adbanao.test. All of them use the password `Demo-pass-123`.

**Logs:** `.run-logs\api.log` and `.run-logs\api.err` (API), `.run-logs\web.log` (pages).

<details>
<summary>Start the parts by hand instead (to see the API's output, or to use the Vite dev server)</summary>

```powershell
docker compose up -d db                                   # 1. database
cd backend
..\.venv\Scripts\python -m alembic upgrade head           # 2. tables up to date
..\.venv\Scripts\python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000   # 3. API (keep open)
```
In a second window, start the pages with one of these:
```powershell
.venv\Scripts\python scripts\serve_frontend.py 5173 127.0.0.1   # same pages as the start script
cd web; npm run dev                                              # or the Vite dev server (web/), port 5173
```
</details>

## 3. Stop

- Press **Ctrl+C** in the start window, or run `.\stop-adbanao.ps1`.
- The database container keeps running, which makes the next start faster. To stop it too:
  `docker compose stop`. Your data stays.

## 4. See what's in the database

### Option A: in the browser (Adminer)
```powershell
docker compose up -d adminer
```
Open http://127.0.0.1:8080 and sign in with:

| Field | Value |
|---|---|
| System | PostgreSQL |
| Server | `db` |
| Username | `adbanao` |
| Password | `adbanao` |
| Database | `adbanao` |

Click a table to see its rows. **Refresh** shows changes after you use the app. Stop Adminer with
`docker compose stop adminer`.

### Option B: on the command line (psql)
Open a SQL prompt inside the database container:
```powershell
docker compose exec db psql -U adbanao -d adbanao
```
Useful commands at the `adbanao=#` prompt:

| Type | To |
|---|---|
| `\dt` | list tables |
| `\d users` | show a table's columns and indexes |
| `\x` | turn on one-field-per-line display (for wide rows) |
| `\q` | leave |

You can also run one query without opening the prompt:
```powershell
docker compose exec db psql -U adbanao -d adbanao -c "select id, email, role from users;"
```
In Git Bash (not PowerShell), put `MSYS_NO_PATHCONV=1 ` in front of `docker compose exec`, otherwise paths get rewritten.

### Ready-made queries
Copy any of these into the `adbanao=#` prompt, or into Adminer's **SQL command**.

```sql
-- Newest users
select id, email, display_name, role, is_active, email_verified_at, created_at from users order by id desc limit 10;

-- Brands with their owner
select b.id, b.name as brand, u.email as owner, b.is_archived
from brands b join users u on u.id = b.user_id order by b.id desc limit 10;

-- Products with their brand
select p.id, p.name, p.price, p.currency, b.name as brand
from products p join brands b on b.id = p.brand_id order by p.id desc limit 10;

-- Ads: status and approval (any edit cancels approval, so approved_at goes back to empty)
select a.id, a.headline, a.status, a.approved_at is not null as approved, a.updated_at from ads a order by a.id desc limit 10;

-- Activity log: what just happened (sign-ups, brands, products, ads, checks, approvals)
select e.created_at, u.email, e.event_type, e.detail
from activity_events e left join users u on u.id = e.user_id order by e.id desc limit 15;

-- Row count per table
select relname as table, n_live_tup as rows from pg_stat_user_tables order by relname;

-- Photos and files kept in the database (when STORAGE_BACKEND=database)
select count(*) files, pg_size_pretty(coalesce(sum(size_bytes),0)) total from stored_files;
```

### Watch changes while you click through the app
This shows the 10 newest activity events and refreshes every 3 seconds. Press Ctrl+C to stop.
```powershell
while ($true) { Clear-Host; docker compose exec -T db psql -U adbanao -d adbanao -c "select e.created_at, u.email, e.event_type, e.detail from activity_events e left join users u on u.id = e.user_id order by e.id desc limit 10;"; Start-Sleep 3 }
```

## 5. Schema changes (migrations)

Table structure is managed by Alembic. The migration files are in `backend\alembic\versions\`. Run every command below
from the `backend` folder:
```powershell
cd backend
```

| To | Command |
|---|---|
| See which migration the database is on | `..\.venv\Scripts\python -m alembic current` |
| List all migrations | `..\.venv\Scripts\python -m alembic history` |
| See the newest migration | `..\.venv\Scripts\python -m alembic heads` |
| Apply all new migrations | `..\.venv\Scripts\python -m alembic upgrade head` |
| Undo the last migration | `..\.venv\Scripts\python -m alembic downgrade -1` |
| Print the SQL of a migration without running it | `..\.venv\Scripts\python -m alembic upgrade 0007:0008 --sql` |
| Make a new migration from model changes | `..\.venv\Scripts\python -m alembic revision --autogenerate -m "short_name"` |

`current` should say the same as `heads`, for example `0008 (head)`. If it shows an older number, run `upgrade head`.
The start script does this for you on every start.

**After you change a model** (`backend\app\db\models.py`), follow these steps:
1. Make the migration with `revision --autogenerate -m "..."`. Then open the new file in `alembic\versions\` and check
   it. Autogenerate can miss things such as renames and data changes.
2. Look at the table before the change: `docker compose exec db psql -U adbanao -d adbanao -c "\d users"`.
3. Apply it with `upgrade head`, then run the same `\d` again to see the change.
4. Test the undo: run `downgrade -1` (the change is gone), then `upgrade head` again. Every migration must undo cleanly.
5. Run the tests on PostgreSQL. This also runs the migration tests, which skip on SQLite. See the next box.

<details>
<summary>Run all tests on a throw-away PostgreSQL (safe: does not touch your app database)</summary>

```powershell
docker run -d --rm --name adbanao-test-pg -e POSTGRES_USER=adbanao -e POSTGRES_PASSWORD=adbanao -e POSTGRES_DB=adbanao_test -p 55432:5432 postgres:19
# wait about 5 seconds, then:
$env:TEST_DATABASE_URL = "postgresql://adbanao:adbanao@127.0.0.1:55432/adbanao_test"
.venv\Scripts\python -m pytest -q          # from the project folder
Remove-Item Env:TEST_DATABASE_URL
docker stop adbanao-test-pg                # removes the container (--rm)
```
</details>

## 6. Start again with an empty database

**This deletes every user, brand, product, ad and photo in your local database.** It does not touch your Windows
PostgreSQL or the live site.
```powershell
.\stop-adbanao.ps1
docker compose down -v        # -v removes the database volume (pg19data)
.\start-adbanao.ps1           # creates empty tables and the admin again
```
Without `-v`, `docker compose down` only removes the containers and keeps the data.

## 7. Problems

| What you see | What to do |
|---|---|
| `password authentication failed for user "adbanao"` | Something else answers on the port, usually PostgreSQL installed on Windows on 5432. See step 1.4 (DB_PORT=5433). |
| The start script waits for minutes, then says it is starting the container | Add `?connect_timeout=5` to `DATABASE_URL` in `.env` (step 1.4). |
| `Docker could not start the database` / `failed to connect to the docker API` | Open Docker Desktop and wait until it says it is running. |
| `Running scripts is disabled` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then try again. |
| `Port 8000 is used by another program` | Close that program, or find it: `Get-NetTCPConnection -LocalPort 8000 -State Listen` |
| AI text says it is plain text | The keys in `.env` are missing or a provider is busy. Check `.run-logs\api.log` for `AI writing failed`. |
| API did not start | Read the last lines of `.run-logs\api.err`. |
