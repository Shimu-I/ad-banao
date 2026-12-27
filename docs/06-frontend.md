# Frontend

The web app: what runs today, the rules every page follows, the design system and where the pages are going.

## What runs today

| App | Where | Served at |
| --- | --- | --- |
| React app (`web/`) | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Router | `/next/` by the API (built into the Docker image); `npm run dev` on http://localhost:5174 locally, proxying `/api` to :8000 |

The React app is the whole front end. The old page addresses (`/`, `/index.html`, `/profile.html`, ...) redirect to the pages below:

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

Phase P4 rebuilds these as React features on a shared design system and removes `legacy/` (P4-12).

## Structure

| Folder in `web/src` | Holds | May import |
| --- | --- | --- |
| `app/` | Router, providers, error boundary, layout | `shared/`, a feature's `index.ts` |
| `features/<name>/` | One part of the product: `api.ts` (hooks), `components/`, `routes/`, tests, and `index.ts`, its only public file | itself, `shared/`, another feature's `index.ts`; the old folders until P4-12 |
| `shared/` | `ui/` (design system), `api/` (client, errors, CSRF), `lib/`, `i18n/` | `shared/` |
| `components/`, `legacy/`, `lib/`, `pages/` | Old code, replaced page by page (P4-04 to P4-12) | anything |

A feature lists its pages in `routes/index.ts`; `app/router.tsx` puts the lists together. Today those routes load the old
pages. `api.ts` and `components/` appear in a feature with its first hook or component. Decision record:
[ADR 0038](adr/0038-frontend-structure-and-eslint.md).

### Calling the API

- `shared/api/schema.d.ts` is generated from `tests/contract/openapi.json` by `npm run gen:api`; never edit it.
- `client` in `shared/api/client.ts` (openapi-fetch) checks paths, parameters and bodies against it and sends the CSRF token.
  In a hook: `useQuery({ queryKey: queryKeys.me, queryFn: () => unwrap(client.GET("/api/v1/users/me")) })`.
- Every failure is an `ApiError` with `status`, `code`, `message`, `requestId` and `details`; status 0 means no connection.
- Query keys come from `queryKeys` in `shared/api/queryKeys.ts`, so a change can refresh all lists of one kind.

### Import rules

ESLint (`web/eslint.config.js`) enforces the table and the strict TypeScript, React hooks and accessibility rules on every
folder except the old ones, which it lists with the task that removes each. That list may only get shorter.
oxlint checks all files. Outside `shared/api`, new code does not call `fetch`.

## Rules for every page

| Rule | In practice |
| --- | --- |
| Plain words | No technical terms. "Issue found" and "Cannot verify" always come with a sentence saying what and why |
| One job per screen | One main button per screen |
| Never lose work | Drafts save as the user types; edits can be undone |
| Colour is never alone | Each result has a colour, an icon and a word |
| Phone first | Touch targets at least 44 px, one column on small screens, tested at 360 px wide |
| Bangla and English | Language switch on every page, remembered between visits; all text through i18n (`web/src/shared/i18n/locales/`) |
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
- A feature never imports another feature's internals; see [Import rules](#import-rules).
- Formatting: Prettier (`web/.prettierrc.json`: width 120; indent and line endings from `.editorconfig`). Run
  `npm run format` before committing; `npm run format:check` is the LINT-WEB-010 gate in `make verify-fast`.
- Commands: `cd web && npm run typecheck && npm run lint && npm run format:check && npm test` (`npm run test:coverage`
  enforces 80% on `features/` and `shared/`).

## Target screens (P4)

Home, sign in and sign up, dashboard, then the ad flow in four screens: details (brand and product facts), generate,
edit and check, approve and download. Brand and account settings sit under the dashboard. The original page-by-page
specification, user journeys and sample views are in the archive:
[18-pages-and-user-flow.md](archive/18-pages-and-user-flow.md), [08-ui-and-home-page.md](archive/08-ui-and-home-page.md).
