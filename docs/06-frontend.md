# Frontend

The web app: what runs today, the rules every page follows, the design system and where the pages are going.

## What runs today

| App | Where | Served at |
| --- | --- | --- |
| React app (`web/`) | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Router | `/next/` by the API (built into the Docker image); `npm run dev` on http://localhost:5174 locally, proxying `/api` to :8000 |
| Old static pages (`frontend/`) | HTML, CSS and plain JavaScript | `/` locally (`scripts/serve_frontend.py` on :5173 via the start script); in the image, the old addresses redirect to `/next/` |

The React app currently wraps the old pages (`web/src/legacy/`) so that one build serves everything:

| Route under `/next` | Page |
| --- | --- |
| `/` | Home (sign in and sign up as `#signin` and `#signup`) |
| `/dashboard` | Brands, products and ads |
| `/create` | Create and edit an ad: words, layout, template, size, background, checks, approve, download |
| `/profile` | Name, business, language, photo, password, email verification, **Your data and account**: export, import, delete ([features/account-data.md](features/account-data.md)) |
| `/forgot`, `/reset` | Forgot and reset password ([features/password-reset.md](features/password-reset.md)) |
| `/terms`, `/privacy` | Terms of use and Privacy notice, in English and Bangla with a language switch |
| `/admin-login`, `/admin` | Admin sign-in and console, one page per menu item ([features/admin-pages.md](features/admin-pages.md)) |

Every page change is animated by one central view transition, and lists show placeholder cards while loading
([features/page-transitions.md](features/page-transitions.md)). The bell ([features/notifications.md](features/notifications.md))
is in the top bar of every signed-in page, and the Create page has a problem-report button
([features/report-a-problem.md](features/report-a-problem.md)).

Phase P4 rebuilds these as React features (`web/src/features/<name>/`) on a shared design system
(`web/src/shared/`) and removes `legacy/` (P4-12).

## Rules for every page

| Rule | In practice |
| --- | --- |
| Plain words | No technical terms. "Issue found" and "Cannot verify" always come with a sentence saying what and why |
| One job per screen | One main button per screen |
| Never lose work | Drafts save as the user types; edits can be undone |
| Colour is never alone | Each result has a colour, an icon and a word |
| Phone first | Touch targets at least 44 px, one column on small screens, tested at 360 px wide |
| Bangla and English | Language switch on every page, remembered between visits; all text through i18n (`web/src/locales/`) |
| Reduced motion | Animation turns off when the system asks |
| Honest wording | "No issues detected", never "guaranteed" or "100% accurate" |
| Loading and empty states | Skeletons while waiting; every empty list says what to do next |
| Errors | What happened and what to try, with the request id; never a raw error code |
| Ownership | A page shows only the signed-in person's data |

Result colours, used everywhere:

| Result | Colour | Icon | Word |
| --- | --- | --- | --- |
| `verified` | Green | Check in a circle | Verified |
| `issue_found` | Red | Flag | Issue found |
| `cannot_verify` | Amber | Question mark | Cannot verify |

## Design system

Cream background, deep green brand colour, Source Serif 4 for headings, Inter for interface text, Noto Sans Bengali for
Bangla. Colours, spacing, radius and type come from tokens (CSS variables and the Tailwind theme), never hard-coded.
Components follow the shadcn/ui pattern (class-variance-authority, tailwind-merge, clsx) with lucide-react icons.

## Code rules

- TypeScript strict; no `any`, no `@ts-nocheck`, no `innerHTML`.
- Server data through TanStack Query; forms through React Hook Form + Zod; all text through i18n (en and bn).
- No business logic in components: it lives in hooks or `lib/`.
- A feature never imports another feature's internals; it uses `shared/` or the feature's `index.ts`.
- Formatting: Prettier (`web/.prettierrc.json`: width 120; indent and line endings from `.editorconfig`). Run
  `npm run format` before committing; `npm run format:check` is the LINT-WEB-010 gate in `make verify-fast`.
- Commands: `cd web && npm run typecheck && npm run lint && npm run format:check && npm test` (`npm run test:coverage`
  enforces 80% on `features/` and `shared/`).

## Target screens (P4)

Home, sign in and sign up, dashboard, then the ad flow in four screens: details (brand and product facts), generate,
edit and check, approve and download. Brand and account settings sit under the dashboard. The original page-by-page
specification, user journeys and sample views are in the archive:
[18-pages-and-user-flow.md](archive/18-pages-and-user-flow.md), [08-ui-and-home-page.md](archive/08-ui-and-home-page.md).
