# Page transitions and loading

How moving between pages is made smooth. Added in #191 (loading) and #193 (transitions). Task P4-12.

## Why it felt abrupt

The router already started a browser view transition, but it was a 140 ms cross-fade, too short to notice. On the free
Render plan the server also sleeps after about 15 minutes idle, so the first load waited a long time. The Dashboard asked
for "who am I" first and only then for its lists, and showed a plain "Loading" line.

## What was done

| Change | Where |
| --- | --- |
| Direction-aware transition: going deeper (Home → Dashboard → Create) slides the new page in from the right, going back from the left, sibling pages (Create/Profile) rise gently; the old page fades out first; about 260 ms in all | `web/src/router.tsx` (`transitionTypes`), `web/src/styles.css` |
| The app top bar has its own transition name, so it stays in place while the page under it moves | `web/src/components/AppHeader.tsx` |
| No animation when the person asks for reduced motion; browsers without view transitions just switch | `styles.css` |
| Dashboard asks for its lists in parallel with the account | `web/src/pages/Dashboard.tsx` |
| Pulsing placeholder cards instead of "Loading", and cards that ease in | `styles.css` (`.sk-card`, `card-in`) |
| Scheduled ping of `/health` and `/health/db` every 10 minutes keeps the free server awake | `.github/workflows/keep-warm.yml` |
| Pages are fetched on hover, on idle and on click (earlier work) | `web/src/lib/prefetch.ts`, `router.tsx` |

## Decisions

- **Browser View Transition API through the router** (one central place, no animation library, no extra wait: the new
  page is shown as soon as it is ready).
- **Depth decides the direction**: Home is the top, the Dashboard one step in, the working pages two. Same page (a hash
  or query change) gets no animation.
- **Subtle and short**: 28 px slide, 160 ms out, 260 ms in; no bounce or zoom.
- **Animations are switched off in the pixel comparison** with the old pages so it compares pages at rest.

## Tests

`web/src/router.test.ts` checks the direction rules (forward, back, level, same page). The look itself is checked by
eye, in a browser that supports view transitions (Chrome, Edge, recent Safari).
