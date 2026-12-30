# ADR 0020: Rate limits are fixed windows counted in PostgreSQL

Status: proposed (2026-12-25, agent, task P2-09). Becomes accepted when the owner merges the pull request.

## Context
Passwords and codes could be guessed, and free AI quota used up, as fast as requests could be sent. The free tier has no Redis
and the app restarts often (deploys, sleep), so counters in memory would be forgotten.

## Decision
- One row per bucket and window in `rate_limit_buckets`, raised by a single upsert, so parallel requests are all counted.
- Every try counts, also a successful one, before the work starts. Counting only failures would let parallel guesses through.
- Per 5 minutes, for one address / one account: sign-in, admin sign-in and sign-up 10 / 5; password reset 10 / 5; codes
  20 / 10; the AI routes together 60 / 20 (new ad, rewrite, AI background, generated text, photo and logo upload, which are
  screened by AI). The numbers are in `app/domain/rate_limits.py`.
- The address is checked first, and a refusal there does not touch the account's counter.
- The answer is 429 with `Retry-After`. The first refusal of a window writes one `rate_limited` line to the activity log.
- Addresses and emails are stored only as SHA-256 digests, for about a day. An IPv6 address counts as its /64 network.
- `APP_CLIENT_IP_HEADER` names the header in which the host's proxy writes the visitor's address. Empty means the address
  uvicorn reports, which with `--forwarded-allow-ips *` is the first `X-Forwarded-For` entry.

## Alternatives
- Counters in memory: forgotten at every restart and separate for each copy of the app.
- Sliding windows: more exact, but a row per request or two reads per check, for little gain at these numbers.

## Consequences
- Around a window's edge, twice the limit can pass in a short time.
- Somebody can keep an account from signing in by using up its 5 tries; it ends with the window.
- People behind one shared address (mobile networks) share its limit.
- If a visitor can make up the first `X-Forwarded-For` entry, the per-address limit can be avoided there until
  `APP_CLIENT_IP_HEADER` is set (go-live check, P8). The per-account limit holds either way.
