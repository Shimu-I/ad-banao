# For team members: get AdBanao, run it, test it, deploy it

Simple steps, in order. Works on **Linux (Ubuntu)** and **Windows**. If something fails, jump to [Problems](#7-problems).

> **Honest note:** the Linux steps are tested every day. The Windows scripts (`.ps1`) have been written but **nobody has run them on Windows yet**. If a Windows step fails, tell the team lead what you saw. That is useful, not a mistake.

**Contents:** [1. Install](#1-install-these-first) · [2. Get the code](#2-get-the-exact-code) · [3. Run it](#3-run-it-on-your-computer) · [4. Test it](#4-test-it) · [5. Your branch](#5-pick-your-feature-branch-and-work) · [6. Deploy](#6-put-it-online-deploy) · [7. Problems](#7-problems) · [8. Tools we use](#8-the-tools-we-use)

---

## 1. Install these first

Use these versions, so your computer behaves like everyone else's and like the CI robot.

| Tool | Version | Linux (Ubuntu) | Windows |
| --- | --- | --- | --- |
| Git | any recent | `sudo apt install git` | https://git-scm.com/download/win (keep the defaults) |
| Python | **3.12** (not 3.13 or newer yet) | `sudo apt install python3 python3-venv` | https://www.python.org/downloads/ → pick a **3.12.x** release. Tick **"Add python.exe to PATH"** |
| Docker | latest | `sudo apt install docker.io docker-compose-v2`, then `sudo systemctl start docker` | https://www.docker.com/products/docker-desktop/ (open it once so it is running) |
| Node.js | **26** (only to work on the React pages in `web/`) | https://nodejs.org/ → LTS 26 | https://nodejs.org/ → LTS 26 |
| Linux extras (ad text and OCR) | | `sudo apt install -y libraqm-dev tesseract-ocr tesseract-ocr-ben` | not needed to start |
| Code editor (optional) | | VS Code | VS Code |

Check your versions (open a terminal; on Windows use **PowerShell**):

```
git --version
python3 --version        # Windows: python --version
docker --version
node --version
```

No Docker? You can still start with SQLite (a simple database file). It is just for quick tries: see step 3, "No Docker".

## 2. Get the exact code

The whole team uses the GitHub repository `Shimu-I/ad-banao`. The main branch we build and deploy from is **`step-01-repo-setup`**.

1. Open a terminal in the folder where you keep projects.
2. Download the code:
   ```
   git clone https://github.com/Shimu-I/ad-banao.git
   cd ad-banao
   ```
3. You are now on `step-01-repo-setup`. Check:
   ```
   git branch --show-current
   git log -1 --oneline
   ```
   The last line is the exact version you have. Two people who see the same line have the same code.
4. Package versions are **locked** in two files, so everyone gets the same libraries:
   - Python: `backend/requirements.txt` (with hashes)
   - React: `web/package-lock.json`
   Do not change them by hand. Use `npm ci` (not `npm install`) for the React app.

Never commit your `.env` file. It holds passwords and keys. It is already ignored by Git.

## 3. Run it on your computer

Run every command **from inside the `ad-banao` folder**.

### First time only

**Linux**
```bash
chmod +x apply-fix.sh start-adbanao.sh stop-adbanao.sh
./apply-fix.sh
```

**Windows (PowerShell, not Command Prompt)**
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\apply-fix.ps1
```

This makes a private Python folder (`.venv`), installs the packages and creates your `.env`.

### Start (every day)

**Linux:** `./start-adbanao.sh`  **Windows:** `.\start-adbanao.ps1`

Wait until it says **AdBanao is running**. Leave the terminal open. Press `Ctrl+C` to stop.

Open these links. Always type **`127.0.0.1`**, never `localhost`:

| What | Link |
| --- | --- |
| The app | http://127.0.0.1:5173/ |
| API test page | http://127.0.0.1:8000/docs |
| Admin sign in | http://127.0.0.1:5173/admin-login.html (email, password and secret word are in your `.env`) |

To stop everything if it is stuck: `./stop-adbanao.sh` (Windows: `.\stop-adbanao.ps1`).

### No Docker (quick try only)

Linux: `./apply-fix.sh --sqlite` then `./start-adbanao.sh`  ·  Windows: `.\apply-fix.ps1 -Sqlite` then `.\start-adbanao.ps1`

### See the new React pages

The React app lives in `web/`. The API serves it at `/next/` once it is built.

```
cd web
npm ci
npm run build
cd ..
```

Start AdBanao again (step above), then open **http://127.0.0.1:8000/next/**.

### Run it exactly like the live site (Docker image)

This builds the same image that runs online. Start the database first (`docker compose up -d db`).

```
docker build -f backend/Dockerfile -t adbanao-api .
docker run --rm --network host -e DATABASE_URL=postgresql://adbanao:adbanao@localhost:5432/adbanao -e FRONTEND_ORIGIN=http://127.0.0.1:8000 -e STORAGE_BACKEND=database -e PORT=8000 adbanao-api
```

Then open http://127.0.0.1:8000/. (`--network host` works on Linux. On Windows Docker Desktop, replace `localhost` in `DATABASE_URL` with `host.docker.internal` and use `-p 8000:8000` instead of `--network host`.)

## 4. Test it

Do this **before every pull request**.

| What | Linux | Windows (PowerShell) |
| --- | --- | --- |
| Backend tests | `make test` | `.venv\Scripts\Activate.ps1` then `pytest` |
| Backend style and types | `make lint` | `ruff check backend` then `mypy backend` |
| Backend tests on PostgreSQL | `make test-pg` | start Docker, then set `DATABASE_URL` as in `.env` and run `pytest` |
| React: style, types, tests | `cd web && npm run lint && npm run typecheck && npm test` | same |

When you open a pull request, GitHub runs all of this again for you (see "CI" in the tools table). Do not merge while anything is red.

## 5. Pick your feature branch and work

Each ad-generation feature has its **own branch**, so people can work at the same time without stepping on each other. The branches already exist on GitHub. They all start from `step-01-repo-setup`.

| Branch | Feature (goal ID) |
| --- | --- |
| `feature/a1-scene-schema` | The ad as layers: the "scene" format (A1) |
| `feature/a2-fonts-text-fitting` | Bangla and English fonts, text that fits its box (A2) |
| `feature/a3-renderer` | Draw the ad image from a scene (A3) |
| `feature/a4-templates-sizes` | Templates and sizes: post, story, banner (A4) |
| `feature/a5-ad-storage-versions` | Save ads and every version (A5) |
| `feature/a6-editing-api` | Edit an ad: change, undo, redo (A6) |
| `feature/a7-resize-replace-photo` | Resize, switch template, replace the photo (A7) |
| `feature/ai-text-writer` | AI writes the description, headline and button text |
| `feature/ai-designer` | AI proposes the layout (after A4) |
| `feature/bg-removal` | Remove the photo background (optional, see `docs/05-ai-engine.md`) |
| `feature/v1-verify-prices` | Check prices and details (V1) |
| `feature/v2-verify-ocr` | Read the ad image and compare the text (V2) |
| `feature/v3-verify-claims` | Find claims the product facts do not support (V3) |
| `feature/v4-verify-brand-photo` | Check brand colours, logo and that the photo is untouched (V4) |
| `feature/v5-reports-fixes` | Plain-language report and one-click fixes (V5) |
| `feature/v6-approval-export` | Human approval, then export (V6) |
| `feature/u4-details-screen` | Screen 1: product details form (U4) |
| `feature/u5-generate-screen` | Screen 2: generate and review text (U5) |
| `feature/u6-editor` | Screen 3: the ad editor (U6) |
| `feature/u7-check-panel` | Check panel with green, yellow, red cards (U7) |
| `feature/u8-approve-export` | Screen 4: approve and export (U8) |
| `feature/t2-postman` | Postman collection, run by Newman in CI (T2) |
| `feature/t3-selenium` | Selenium browser tests (T3) |
| `feature/t4-smoke-test` | Check the live site after every deploy (T4) |

The tasks, in order and with "done when" for each, are in the task ledger (`docs/agent/TASKS.md`, kept by the owner). The old goal list is `docs/archive/07-roadmap.md`.

### Your routine

1. Take one branch. Tell the team so nobody else takes it.
2. Switch to it:
   ```
   git fetch origin
   git checkout feature/a1-scene-schema
   ```
3. **Every morning**, bring in what others finished:
   ```
   git pull origin step-01-repo-setup
   ```
   (If Git reports a conflict, fix the marked lines, then `git add -A` and `git commit`. Ask for help if unsure.)
4. Work in small steps. Commit often, with a short message that starts with a type: `feat:`, `fix:`, `docs:`, `test:`.
   ```
   git add -A
   git commit -m "feat: validate scene layers"
   git push
   ```
5. When a piece works, open a **pull request** on GitHub from your branch **into `step-01-repo-setup`**. Keep it small. Say what you tested and what you did not.
6. Wait for the green checks. Another member reads it. Then merge.
7. Name the task id in the pull request title (for example `(P1-07)`); the owner marks it done in the task ledger.

Rules:

- Never push straight to `step-01-repo-setup`. Always a pull request.
- Merging to `step-01-repo-setup` **puts it online automatically** (after the checks pass). Do not merge broken work.
- Never commit `.env`, passwords or API keys. This repository is public.
- Need a new feature branch? `git checkout -b feature/<goal-id>-short-name` from `step-01-repo-setup`, then `git push -u origin feature/<goal-id>-short-name`.

## 6. Put it online (deploy)

Everything is free and needs **no credit card and no domain**: Render runs the app, Neon holds the database.

**After the first time, deploying is automatic.** Merge a pull request into `step-01-repo-setup`, wait about 2 minutes, and the live site updates.

First time only (one person does this, once; it is already done for the team's live site at https://adbanao.onrender.com):

1. **Neon** (https://neon.tech): sign up, create a project in the region **Singapore**, choose PostgreSQL **18 or newer**. Copy the **direct** connection string (it ends with `?sslmode=require`). Keep it secret.
2. **Render** (https://render.com): sign up with GitHub. No card.
3. Render dashboard: **New** → **Blueprint**. Pick the repository `Shimu-I/ad-banao` and the branch `step-01-repo-setup`. Render reads `render.yaml`.
4. When it asks for values, fill in:
   - `DATABASE_URL`: the Neon string.
   - `FRONTEND_ORIGIN`: `https://adbanao.onrender.com` (use the real address Render gives you).
   - `GEMINI_API_KEY`, `GROQ_API_KEY`: leave empty for now. The site works without them. Only AI text needs them.
5. Click **Apply**. Wait a few minutes while Render builds the Docker image.
6. Open the address. Check `/health` and `/health/db`. Both should say `ok`.
7. Try: sign up, sign in, create a brand, upload a logo.

The free plan sleeps after 15 minutes without visitors. The first visit after that takes about a minute.

Details and fixes: `docs/07-operations.md` (Deploy).

## 7. Problems

| What you see | Do this |
| --- | --- |
| `Permission denied` on a `.sh` file (Linux) | `chmod +x *.sh` |
| `Running scripts is disabled` (Windows) | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `python is not recognized` (Windows) | Install Python again and tick **Add to PATH** |
| The page does not open | Use `http://127.0.0.1:5173`, not `localhost` |
| Port already in use | `./stop-adbanao.sh` (Windows: `.\stop-adbanao.ps1`), then start again |
| The database does not start | Is Docker open and running? Or use the SQLite quick try |
| You still see an old page | Press `Ctrl+Shift+R` or use a private window |
| A test fails only sometimes | Run it again. If it keeps failing, tell the team which test |

More: `docs/07-operations.md` has the guide and more fixes.

## 8. The tools we use

| Tool | What we use it for | What it does (simple English) |
| --- | --- | --- |
| **Frontend (what people see)** | | |
| React 19 | All new pages | A library that builds web pages from small reusable pieces |
| TypeScript 7 | Code for the React pages | JavaScript that checks your code for mistakes before it runs |
| Vite 8 | Build and test server for the React pages | Packs the React code into fast files and reloads while you edit |
| Tailwind CSS 4 | Styling | Small ready-made style classes written directly in the page |
| TanStack Router | Moving between React pages | Decides which page shows for which web address |
| TanStack Query | Getting data from our API in React | Fetches data and remembers it so pages feel quick |
| React Hook Form + Zod | Forms (sign up, product details) | Handles form input and checks it is valid |
| i18next | English and Bangla | Switches all page text between languages |
| Konva (`react-konva`) | The ad editor (planned) | Draws on a canvas so you can drag, resize and rotate parts of the ad |
| Vitest + Testing Library | React tests | Runs small automatic checks on the React pages |
| Oxlint | React code style | Finds careless mistakes in the code very fast |
| **Backend (the server)** | | |
| Python 3.12 | All server code | The programming language of the server |
| FastAPI | The API | Receives requests from the pages and sends answers; also makes the `/docs` test page |
| Uvicorn | Runs FastAPI | The program that keeps the API listening for requests |
| Pydantic | Checking data | Makes sure data has the right shape before we use it |
| SQLAlchemy | Talking to the database | Lets Python code read and write database tables |
| Alembic | Database changes | Updates the database tables safely when the app changes |
| psycopg | Database connection | The driver that connects Python to PostgreSQL |
| boto3 | Photo storage in a bucket (optional) | Talks to S3-style storage; today photos are stored in the database |
| **Database** | | |
| PostgreSQL 19 | Real database (users, brands, products, ads) | Stores all data in tables, safely |
| SQLite | Quick tries without Docker | A tiny database in one file |
| Neon | Free online PostgreSQL | Hosts our live database |
| **Ad making and checking** | | |
| Pillow | Drawing the finished ad image | Python library that opens, edits and saves images |
| Raqm / HarfBuzz | Bangla letters | Shapes Bangla text correctly so joined letters look right |
| Tesseract OCR | Reading text from the ad image | Reads words in a picture, so we can check the ad says what it should |
| OpenCV | Optional image checks | A library for analysing pictures |
| Gemini and Groq (free tiers) | AI writing | Online AI models that write the description, headline and button text |
| **Testing** | | |
| pytest | Backend tests (428 so far) | Runs automatic checks on the server code |
| Playwright | Browser tests | Opens a real browser and clicks through the pages |
| moto | Tests for photo storage | Pretends to be S3 so tests need no real account |
| Postman + Newman | API tests (planned, T2) | Sends test requests to the API and checks the answers |
| Selenium | Browser tests (planned, T3) | Another tool that clicks through the pages in a real browser |
| Ruff | Python code style | Finds style mistakes and fixes many by itself |
| mypy | Python type checks | Finds wrong kinds of values before the code runs |
| **CI / CD (automatic checks and deploy)** | | |
| Git and GitHub | Keeping the code, branches and pull requests | Saves every change and lets many people work together |
| GitHub Actions | CI: runs on every pull request | A robot that runs all tests and builds for you |
| `uv` | Making the locked package lists | Works out exact package versions so everyone has the same ones |
| Render | CD: hosts the live site and updates it after merges | Runs our Docker image on the internet for free |
| **Docker and packaging** | | |
| Docker | Packing the app so it runs the same everywhere | Puts the app and everything it needs into one box |
| Docker Compose | Local PostgreSQL | Starts several boxes (here: the database) with one command |
| `Dockerfile` | Builds our app image | The recipe for the box: build React, install Python, start the API |
| **Team and planning** | | |
| `docs/` folder | Plans, decisions and guides | All project writing lives here. Start with `docs/README.md` |
| Task ledger | Tasks and progress | `docs/agent/TASKS.md` (kept by the owner) is the only tracker. The old roadmap and tracker are in `docs/archive/` |
| Jira (planned) | Task board | Shows who is doing what |

The technology in use: `docs/02-architecture.md` (exact versions are in the lock files). Free image and AI tools, with their licences: `docs/05-ai-engine.md`.
