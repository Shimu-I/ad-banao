# Frontend

The web app: what runs today, the rules every page follows, the design system and where the pages are going.

## What runs today

| App | Where | Served at |
| --- | --- | --- |
| React app (`web/`) | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Router | `/` by the API (built into the Docker image); `npm run dev` on http://localhost:5174 locally, proxying `/api` to :8000 |

The React app is the whole front end, served at `/`. An address that begins with `/next/`, as every page did before P4-12, leads to the
same page without it. The API answers under `/api/`; an unknown address there is a JSON error, not a page.

| Route | Page |
| --- | --- |
| `/` | Home |
| `/signin`, `/signup`, `/verify-email` | Sign in, sign up with the emailed code, confirm the address of an older account |
| `/dashboard` | Every saved ad with its status, filters by status and product |
| `/ads/<id>` | One ad: checks, approve, download, share, post text, history |
| `/brands`, `/products` | List, add, change, archive and restore brands and products, with logo and photo |
| `/briefs` | List, add, change, archive and restore briefs and own audiences, in two tabs; a brief can be filled in from free words |
| `/briefs/<id>` | Three suggested ads for a brief with the reasons; picking one makes an ad and opens its page |
| `/create` | Create and edit an ad: words, layout, template, size, background, checks, approve, download |
| `/profile` | Name, business, language, photo, password, **Your data and account**: export, import, delete ([features/account-data.md](features/account-data.md)) |
| `/forgot`, `/reset` | Forgot and reset password ([features/password-reset.md](features/password-reset.md)) |
| `/terms`, `/privacy` | Terms of use and Privacy notice, in English and Bangla with a language switch |
| `/admin-login`, `/admin`, `/admin/users`, `/admin/users/<id>`, `/admin/activity`, `/admin/analytics`, `/admin/notifications`, `/admin/reports` | Admin sign-in and console ([features/admin-pages.md](features/admin-pages.md)) |

Every page change is animated by one central view transition, and lists show placeholder cards while loading
([features/page-transitions.md](features/page-transitions.md)). The bell ([features/notifications.md](features/notifications.md))
is in the top bar of every signed-in page, and the Create page has a problem-report button
([features/report-a-problem.md](features/report-a-problem.md)).

The app can be installed: `web/public/manifest.webmanifest` and `web/public/icons/`. Its addresses are relative, so it works
wherever the app is served. There is no service worker yet (P7-10).

## Structure

| Folder in `web/src` | Holds | May import |
| --- | --- | --- |
| `app/` | Router, providers, error boundary, layout | `shared/`, a feature's `index.ts` |
| `features/<name>/` | One part of the product: `api.ts` (hooks), `components/`, `routes/`, tests, and `index.ts`, its only public file | itself, `shared/`, another feature's `index.ts` |
| `shared/` | `ui/` (design system), `api/` (client, errors, CSRF), `lib/`, `i18n/`, `testing/` (helpers for tests) | `shared/` |

A feature lists its pages in `routes/index.ts`; `app/router.tsx` puts the lists together. ESLint reports a file in any other
folder of `src` that imports from these. `api.ts` and `components/` appear in a feature with its first hook or component.
Decision record: [ADR 0038](adr/0038-frontend-structure-and-eslint.md).

### Calling the API

- `shared/api/schema.d.ts` is generated from `tests/contract/openapi.json` by `npm run gen:api`; never edit it.
- `client` in `shared/api/client.ts` (openapi-fetch) checks paths, parameters and bodies against it and sends the CSRF token.
  In a hook: `useQuery({ queryKey: queryKeys.me, queryFn: () => unwrap(client.GET("/api/v1/users/me")) })`.
- Every failure is an `ApiError` with `status`, `code`, `message`, `requestId` and `details`; status 0 means no connection.
- Query keys come from `queryKeys` in `shared/api/queryKeys.ts`, so a change can refresh all lists of one kind.

### Who may open a page

- A route says it with `access` in its feature's `routes/index.ts`: `signed-in`, `confirmed` (address confirmed), `admin`,
  `signed-out` or `unconfirmed`. Without it the page is open to everyone. The router checks before the page loads.
- Others go to the sign-in page and come back afterwards: the page they wanted is in `next`, and `returnPath` follows only
  paths inside this app.
- `meQuery` holds the signed-in person. An API answer 401 ends the session for the whole app; a page does not handle it.
- `admin` asks `GET /admin/session`, because only a session made with the secret word opens the console; anyone else gets the admin
  sign-in page.
- The API checks every request itself; a guard only spares the person a page that would fail.

Decision record: [ADR 0040](adr/0040-sign-in-pages-and-route-guards.md).

### The picture of an ad

- The server draws every ad; no page draws one itself. Sizes, places, colours, backgrounds and limits come from the render spec:
  `RenderSpecGate` in `features/editor` loads it before the editor opens.
- `createPreviewer` asks for a new picture 300 ms after the last change, one at a time. When that fails, the saved picture is shown.

Decision record: [ADR 0041](adr/0041-render-spec-and-server-previews.md).

### Editing an ad

- The page is `features/editor/routes/Create.tsx`, with one component for each card. `session.ts` holds what the page knows and
  talks to the server; `onAd.ts` turns the pointer and the keys into actions.
- `editorReducer` in `features/editor` makes every change to an ad and keeps 50 undo steps. It is a pure function.
- Changes made in many parts (a drag, a slider, typing) are `live` until `settle` makes them one step.
- Keys: arrows move a piece by 1%, with Shift by 10%; Delete hides it; Ctrl or Cmd with Z and Y go back and forward. In a text
  box these keys belong to the box.
- The draft is saved 1.5 s after the last change, and when the tab is hidden or the page is left.

Decision record: [ADR 0042](adr/0042-editor-reducer.md).

### Brands and products

- `CollectionPage` in `shared/ui` lists records and handles archive and restore; `features/brands` and `features/products` give it
  their data, card and form. `framed: true` in a route shows the page inside the top bar (`app/AppFrame.tsx`).
- The hooks in `shared/api/collection.ts` keep the list right. Archiving shows at once and is taken back when the server refuses.
  Restoring and saving wait for the server, which can refuse a name.
- `useSave` sends the fields, then the picture. When only the picture is refused, the next try changes the same record.
- Zod schemas repeat the API's limits, and tests compare the text lengths with `openapi.json`. The price is sent as it was typed.
- The brand form also holds the brand's profile (`BrandProfileFields.tsx`). Only the parts of it that changed are sent. `BrandColors.tsx` can take the colours
  from the logo, also from one that is not saved yet; the person decides with Save.
- `prepareForUpload` in `shared/lib/photoPrep.ts` makes a picture smaller only when it is over the upload limit.

### Remove background

- `features/editor/cutout.ts` runs the model; `session.ts` shows the result, and Keep sends it to the server, which cuts the stored photo itself ([ADR 0055](adr/0055-the-browser-finds-the-outline-the-server-cuts.md)).
- The runtime and the model are lazy chunks: nothing is loaded before the button is pressed. A build without the feature: `VITE_FEATURE_CUTOUT=false npm run build`.
- A photo that is not saved yet is cut when the ad is made; if the server refuses, the ad shows the original photo and the page says so.

### Taps during a page change

`app/taps.ts` passes a tap on to the page when it comes while the change between two pages is animated; the browser itself would lose it.

### The scorecard

- `features/ads/components/Scorecard.tsx` shows the results by category; `levels.ts` turns `result` and `blocking` into red, amber and green ([ADR 0061](adr/0061-the-scorecard-three-colours-and-fix.md)).
- `useFix` puts the new version and its check into the cache, so the page does not check again. `useIsFixing` closes Approve, Download and Share meanwhile.

### Read the words back

- `features/ads/readPicture.ts` reads each piece of a finished ad with Tesseract.js; `useReadBack` sends the text to the server, which compares it ([ADR 0060](adr/0060-the-browser-reads-the-server-judges.md)).
- `readBackFiles` in `vite.config.ts` puts the worker, its WebAssembly and the language files into `assets/reader-<fingerprint>/`, and serves them in development. They are loaded when the button is pressed.

### Briefs and audiences

- `features/briefs` uses the same `CollectionPage` in two tabs. The price in the brief form belongs to the product: a changed one is saved there first.
- `/briefs/<id>` waits for the job with `finishedJob` in `shared/api/jobs.ts`. The editor gets the places and colours of a picked ad from `arrangements` in the render spec and the ad's `design`.
- `BriefWords.tsx` sends the seller's words and shows a chip for each value that was filled in. A chip leads to its box and goes when the value is changed.
- A person who leaves a list on "Choose for me" sends nothing for it, and the server fills it in.

### Gallery and ad page

- Both are in `features/ads`. The gallery's filters are part of the address (`?status=approved&product=7`), and the server applies them.
- The page of an ad runs the server's checks each time it opens, because the product may have changed. A new problem takes the approval back.
- Approve needs a passed check of the version shown; Download and Share need its approval. The server enforces both; the page explains them.
- Share fetches `GET /ads/{id}/download`, then opens the device's share window with the file and the text. If the browser wants a fresh click, the
  page asks for one. Without a share window it saves the file and copies the text.
- "Use this version" copies an earlier version into a new one, which needs its own check and approval.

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
| Bangla and English | Language switch on every page, remembered between visits; all text through i18n (`web/src/shared/i18n/locales/`); `web/src/test/i18n.test.ts` fails on text in a component and on a key that does not exist. The language of an ad is separate: its canvas and texts carry their own `lang` |
| Reduced motion | Every animation and transition turns off when the system asks (one rule in `web/src/styles.css`) |
| Accessible names | A control's name contains the words it shows; decorative marks such as the "a." of the logo are drawn with CSS. axe fails the build on a serious finding |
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

Cream background, deep green brand colour, DM Sans for all text and Noto Sans Bengali for Bangla. Pages use only what is
below. Decision record:
[ADR 0039](adr/0039-design-system-on-native-elements.md).

### Tokens

`shared/ui/tokens.css` holds every value once per theme; Tailwind classes use the names. Never write a colour or a size by hand.

| Kind | Classes |
| --- | --- |
| Grounds | `bg-canvas` (page), `bg-surface` (cards), `bg-sunken` (hover), `bg-field` (text boxes) |
| Text and lines | `text-fg`, `text-fg-soft`, `text-outline` (links, open tab), `border-line` (decoration), `border-control` (edges a person must see) |
| Actions | `bg-brand` with `text-on-brand`, `bg-danger` with `text-on-danger`; `-strong` for hover |
| Results | `success`, `warning` and `error`, each as `bg-…-bg` with `text-…-fg` |
| Type | `text-caption`, `text-body`, `text-lead`, `text-heading`, `text-title`, `text-display` |
| Shape | `rounded-control`, `rounded-card`, `shadow-raised`; spacing in steps of 4 px (`p-4`), `min-h-touch` (44 px) |

- The theme follows `data-theme` on `<html>` (`light` or `dark`), so no `dark:` classes are needed.
- Both fonts are served by the app (Fontsource packages, SIL Open Font License). A browser fetches a file only when a page
  uses its letters.
- `tokens.test.ts` fails when a theme misses a token, a text pair has less than 4.5 to 1 contrast, or a line less than 3 to 1.
- Artwork and layouts that classes cannot express go into a CSS module beside the component (`Hero.module.css`). It uses the
  `--ui-*` variables; a colour of its own is allowed only for artwork (the home page keeps its greens in `page.module.css`).
- `styles.css` holds what every page starts from: ground, font, smooth scrolling, the zoom of big screens (`--z`) and less
  motion for people who ask for it.
- Join classes with `cn()`; a new type size also goes into `TEXT_SIZES` in `shared/lib/utils.ts`.

### Components

Import from `@/shared/ui`. Icons come from lucide-react.

| Component | Notes |
| --- | --- |
| `Button`, `IconButton` | `variant`: primary, secondary, ghost, danger. `loading` ignores clicks and keeps the focus. `buttonStyles()` for a link that looks like a button |
| `Input`, `Textarea`, `Select`, `Checkbox` | Take `label`, `hint` and `error`; `{...register("name")}` of React Hook Form works on them |
| `PasswordInput` | An `Input` with a button that shows the password |
| `LanguageSwitch`, `ThemeSwitch` | For the top bar of a new page; both are remembered |
| `CollectionPage`, `FormSheet`, `PictureInput`, `Notice` | A page of records, a form at the side, a picture with its preview, a message about a form |
| `Dialog`, `Sheet` | `open`, `onClose`, `title`, `footer`. A sheet comes from the bottom on phones. What was typed is gone when it closes; `holdsInput` keeps a click outside from closing it |
| `ToastProvider`, `useToast` | `toast(text, "success")`; the provider is in `app/providers.tsx`. An error stays until closed; one inside an open dialog belongs in the dialog |
| `Tabs`, `Tooltip` | Tabs move with the arrow keys. A tooltip never holds something a person needs |
| `Skeleton`, `EmptyState`, `ErrorState` | Loading, nothing there, failed: every list has all three |

Component tests end with `expect(await accessibilityProblems()).toEqual([])` from `@/shared/testing/axe`.

## Code rules

- TypeScript strict; no `any`, no `@ts-nocheck`, no `innerHTML`.
- Sentences of the server are shown with `serverText(message, words)` or `findingText(check)` (`shared/i18n/serverWords.ts`, [ADR 0063](adr/0063-a-sentence-of-the-server-has-a-code-and-values.md)), never as they come; their texts are in `locales/server.en.ts` and `server.bn.ts`.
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
