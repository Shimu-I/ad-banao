# ADR 0032: The daily AI allowance of a person is counted in the database

Status: proposed (2026-12-26, agent, task P3-09). Becomes accepted when the owner merges the pull request.

## Context
The number of AI backgrounds a person made today was kept in the memory of the process. A restart (every deploy, every wake-up
on the free tier) gave everyone a new allowance, and two copies of the app counted separately.

## Decision
- One row per person, UTC day and kind in `ai_usage`. `QuotaService` counts before the work starts, with one statement that
  adds only while the total stays within the limit, so parallel tries cannot pass it together.
- A failed painting is given back, to the day it was taken from. Once there is a picture the turn is used, also when saving
  the ad fails afterwards: the provider's free allowance is gone, and giving it back would let two edits at once paint for free.
- The limits stay in the settings (`AI_BACKGROUND_DAILY_LIMIT`). The refusal is still 429 with "today" in its message, now
  with `Retry-After`: the seconds until midnight UTC.
- `ai_background` is the only kind. A new one needs a value in `QuotaKind`, a name, a limit and a revision for the CHECK.

## Alternatives
- The buckets of the rate limits (ADR 0020): they never give a hit back and are deleted after a day.
- The AI router's calls per provider in the same table: they belong to the whole site, and `user_id` is part of the key.
  They stay in memory until P5-15 (planned as P7-13).

## Consequences
- A server that stops in the middle of a painting does not give the turn back.
- The day changes at 06:00 in Bangladesh, as it already did on the hosted server, whose clock is UTC.
- Old days are kept, at most one small row per person and day. They go with the account.
