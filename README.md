# AdBanao

**Create smarter. Verify better. Advertise confidently.**

## What it is

AdBanao turns the details and photo a small business enters **once** into a finished **image ad** and a ready-to-post **product description**. The owner can edit everything on the ad, then download it. The original photo is never regenerated or changed by AI.

**Live demo:** https://adbanao.onrender.com

```mermaid
flowchart LR
    A["1. Add your product<br/>photo, name, price"] --> B["2. Create my ad<br/>picture + words + post text"]
    B --> C["3. Edit on the ad<br/>type, move, resize, colour"]
    C --> D["4. Download PNG<br/>or copy the post text"]
```

## What you can do

- **One form:** photo, product name, price, currency, brand and logo.
- **Ad picture in four sizes:** Facebook post, Square, Story and Banner, with five colour templates and four watercolour backgrounds.
- **Edit like Canva:** double-click any text to type in it, drag a corner to make it bigger or smaller, move pieces, hide or delete them, add your own text, and choose which part of the photo shows (drag and zoom).
- **Full colour control:** the ad colour, the price badge, the button and every text colour.
- **Written by AI, and it says so:** headline, tagline, button words and description come from Groq or Gemini, using only the facts you entered. If AI is not available, plain text is used and the page tells you.
- **Post description for social media:** Facebook, Instagram, WhatsApp and a short version, built from your own details and editable.
- **Undo and redo:** up to 10 steps each. Every change is saved to your account.
- **Remove the photo background in the browser** (experimental, still being fixed).
- **Accounts:** sign up, sign in, profile with photo crop and zoom, dashboard of saved ads, and an admin console.
- **English and Bangla** page language.

## Coming next

Checks that show "Verified / Issue found / Cannot verify" for prices and claims, then human **approval** before export, forgot-password by email, and Sign in with Google. What works today: [docs/01-product.md](docs/01-product.md#what-it-does-today).

## How it is built

| Part | Technology |
| --- | --- |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, Alembic |
| Database | PostgreSQL (Neon online, Docker locally). SQLite for a quick start |
| Ad pictures | Pillow draws the final PNG on the server |
| AI writing | Gemini and Groq free tiers, with a basic-text fallback |
| Frontend | TypeScript, Vite, TanStack Router (in `web/`); the editor runs in the browser |
| Tooling | pytest, Ruff, vitest, GitHub Actions, Docker, Render |

Reasons for each choice: [docs/02-architecture.md](docs/02-architecture.md#technology) and the [decision records](docs/adr/README.md).

**New team member? Start with [FOR_TEAM_MEMBER.md](FOR_TEAM_MEMBER.md):** install, get the code, run, test, pick a feature branch, deploy.

## Quick start (Linux)

```bash
sudo apt install -y python3-venv libraqm-dev tesseract-ocr tesseract-ocr-ben
make setup
source .venv/bin/activate
make test
make run        # http://localhost:8000/docs
```

Add your own free Gemini or Groq key to `.env` for AI writing. Never commit `.env`. Run `make help` for all commands.

## Documentation

All documentation is in [docs/](docs/). Start with [docs/README.md](docs/README.md), which lists every file in reading order.
