# AdBanao

**Create smarter. Verify better. Advertise confidently.**

![The AdBanao Home page](docs/images/home.png)

*The AdBanao Home page, taken from the app running locally. The product picture inside the hero is an illustration that is part of the page design.*

**Live demo:** <https://adbanao.onrender.com> (it runs on a free plan, so the first visit after a quiet period can take about a minute to load)

## Project overview

AdBanao helps small businesses make social media ads. The owner enters a product's details and a photo once. AdBanao then creates an image ad and the words that go with it: a headline, a tagline, button text and a post description in English or Bangla.

The owner can edit the ad, check it, approve it and download it. The product photo and the price are never created or changed by AI.

## The problem

Many small shop owners, especially those who sell on Facebook and Instagram, have no designer and little time. Making one ad often means using several tools: one for the picture, one for the words and one for the post text. General AI tools can also make mistakes that matter in advertising, such as changing how a product looks or inventing a price, a discount or a claim.

AdBanao tries to reduce this work and these mistakes. It writes text only from the facts the owner entered, keeps the original photo untouched, and asks a person to approve the ad before it can be downloaded.

## Key features

- **One form for everything:** product name, price, currency, key features, photo, brand name, colours and logo.
- **Image ads in four sizes:** Facebook post, Instagram square, story and banner, with five colour templates.
- **An editor in the browser:** change text, move and resize parts of the ad, change colours, and choose which part of the photo shows. Undo and redo are supported.
- **AI-written text with a fallback:** Gemini, Groq, OpenRouter or Cloudflare write the words from the entered facts. If no AI service is available, the app uses plain text and says so.
- **Post descriptions:** text for Facebook, Instagram, WhatsApp and a short version.
- **Checks with reasons:** price, claims, brand and photo integrity. Each result is "verified", "issue found" or "cannot verify".
- **Human approval:** an ad can be downloaded only after a person approves its current version. Any later edit cancels the approval.
- **Accounts:** sign up with an email code, sign in, profile, a dashboard of saved ads, and an admin console for the team.
- **English and Bangla** page language.

## How it works

```mermaid
flowchart LR
    A["1. Add product<br/>photo, name, price"] --> B["2. Generate<br/>ad image and text"]
    B --> C["3. Edit<br/>text, layout, colours"]
    C --> D["4. Check<br/>price, claims, photo"]
    D --> E["5. Approve and download<br/>PNG image"]
```

1. The owner signs up, confirms their email with a code, and fills in one form.
2. The server asks an AI service (Gemini or Groq) for the ad words, using only the facts entered. The server then draws the ad picture with Pillow.
3. The owner edits the ad in the browser. Every change is saved and the ad is drawn again.
4. AdBanao checks the ad again after every edit and explains each result.
5. When the latest check has passed, the owner approves the ad and downloads it.

## Technology stack

| Development area | Technologies |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, TanStack Router and Query, React Hook Form with Zod, i18next (English and Bangla). The app lives in `web/` |
| Backend | Python, FastAPI, SQLAlchemy, Pydantic, Alembic (database migrations) |
| Database | PostgreSQL (Docker locally, Supabase online). SQLite for a quick start without Docker |
| AI / ML | Google Gemini and Groq for ad text. Pillow draws the ad images on the server. Optional: Cloudflare Workers AI (FLUX) for painted backgrounds, and in-browser background removal with u2netp through ONNX Runtime Web. Tesseract.js reads the words of a finished ad back in the browser |
| Tools & deployment | pytest, Ruff, mypy, Vitest, Selenium, Postman and Newman, GitHub Actions, SonarCloud, Docker, Render |

Reasons for each choice are in [docs/02-architecture.md](docs/02-architecture.md#technology) and the [decision records](docs/adr/README.md).

## Limitations

- AdBanao is a student and team project in active development, and some planned features are not built yet.
- The checks are not perfect. They compare the ad with the facts the owner entered, and they cannot catch every mistake. A person must always review the ad.
- Reading the text back out of the finished image (OCR) is not built yet.
- AI text in Bangla is weaker than in English, because it relies on free AI services.
- The editor covers basic edits. It is not a full design tool.
- Free AI services have daily limits and can change their models or terms. The app then falls back to plain text.
- Background removal works in the browser with a small model. Thin parts such as straps can be lost, so look at the result before you keep it.
- The live site runs on free hosting, so it sleeps when idle and starts slowly.
- Sign in with Google is not available.
- The Windows start scripts were written but have not been tested on Windows. The Linux steps are tested.

## Future goals

- Fact-check text read back from the image (OCR).
- Sign in with Google.
- A page that shows the earlier versions of an ad.
- Better Bangla text quality and more templates.
- Ownership confirmation for uploaded photos, and warnings for restricted products.

The full plan is in the task list under [docs/agent/](docs/agent/), and the current state of each feature is in [docs/01-product.md](docs/01-product.md#what-it-does-today).

## Run it locally

New team members should start with [FOR_TEAM_MEMBER.md](FOR_TEAM_MEMBER.md). It covers installing, running, testing and deploying.

```bash
sudo apt install -y python3-venv libraqm-dev tesseract-ocr tesseract-ocr-ben
make setup
source .venv/bin/activate
make test
make run        # API and docs at http://localhost:8000/docs
```

Add your own free Gemini or Groq key to `.env` for AI writing, and never commit `.env`. Run `make help` to see every command.

## Documentation

All documentation is in [docs/](docs/). Start with [docs/README.md](docs/README.md), which lists every file in reading order. Security reports go through [SECURITY.md](SECURITY.md).

## License

This project is released under the [MIT License](LICENSE).

## Contributors

- **Jasmin Sultana Shimu** ([@Shimu-I](https://github.com/Shimu-I)): project owner, backend, AI, React pages and CI
- **Chowdhury Naqib Bin Ershad** ([@CrankyBuddy](https://github.com/CrankyBuddy)): quality gates, tests, approval flow and documentation
- **Nafisa-15** ([@Nafisa-15](https://github.com/Nafisa-15)): engineering baseline and repository housekeeping
- **Md Rahadul Islam** and **Hirock**: early README contributions
