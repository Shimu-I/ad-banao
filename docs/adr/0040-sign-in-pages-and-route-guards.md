# ADR 0040: One cached answer decides who is signed in, and the router checks it before a page opens

Status: proposed (2026-12-27, agent, task P4-04). Becomes accepted when the owner merges the pull request.

## Context
Sign-in was an iframe over the home page that talked to it through `window.AdBanaoAuth`. Each page asked the server who was
signed in, and each reacted in its own way when nobody was. A session that ended while a page was open showed as a failed
list or a failed save.

## Decision
- `GET /users/me` is one TanStack Query (`meQuery` in `features/auth/session.ts`), null for a visitor. Signing in or out
  empties the whole cache, so nothing of the person before stays on the screen.
- A route names who may open it (`access` in its `FeatureRoute`). The guards in `features/auth/guards.ts` check it in
  `beforeLoad` and send others to `/signin`, `/verify-email` or `/admin-login` with the page they wanted in `next`.
- `next` can be written by anyone who makes a link. `returnPath` follows only a path inside this app.
- A 401 on any API call ends the session here too. It is noticed around `window.fetch`, because the old pages still
  call `fetch` themselves. A 403 that says the account is suspended does the same. Refused sign-ins do not count.
- The guards are for convenience. The API still checks every request, and the admin console still refuses people who are no admin.

## Alternatives
- A check in each page: that is what let pages differ, and the page is shown before the check.
- Middleware on the typed client only: the old pages would not notice an ended session until P4-12.
- Remembering the wanted page in the browser's storage: it is lost in another tab and stays after it is no longer true.

## Consequences
- Good: every new page is guarded by one word in its route list, and there are no globals on `window` for signing in.
- The first guarded page waits for `/users/me`; after one second a placeholder shows.
- Work not yet saved in the editor is lost when the session ends (P4-07 saves drafts).
- The wrapper around `window.fetch` stayed when the old pages went (P4-12): pictures, imports and reports are sent without the
  typed client, and the tests of ended sessions check it there.
- Links to `/next/#signin`, `/next/#signup` and `/next/?email_link=invalid` still work through redirects.
