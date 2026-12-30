# ADR 0048: The AI router counts its calls in the database

Status: proposed (2026-12-30, agent, task P5-08). Becomes accepted when the owner merges the pull request.

## Context
The daily budgets of the AI router (ADR 0021) were counted in the memory of the process. Every deploy and every wake-up on the free tier gave each provider
a new budget, and two copies of the app counted separately. P5-14 will spend what is left of a day's budget, so the count has to be right.

## Decision
- One row per UTC day and provider in `ai_provider_usage` (0056). One statement adds a call only while the total stays below the budget, as in ADR 0032, so
  parallel calls and several copies cannot pass it together.
- The count commits by itself, in a session of its own, before the call is made. No transaction is open while a provider is asked.
- `app/ai` may not import the database. The router takes a `CallCounts`; the app gives it `ProviderCalls` (`app/services/provider_calls.py`), and without one it
  counts in memory (tests, a single check outside the app).
- When the database cannot count, the call is not made. The seller gets the text that needs no AI.
- Which provider is passed over after failures stays in memory. After a restart it is asked again, which costs at most two calls.

## Alternatives
- `ai_usage`: its key has a person, and these calls belong to the whole site.
- Going on without counting when the database fails: could pass a free limit, and the request needs the database anyway.
- Reading the count first and writing it later: parallel calls would pass the budget.

## Consequences
- A call that failed stays counted, because the provider may have counted it too.
- Old days are kept: at most one small row per provider and day.
- Backgrounds are still not in the Cloudflare count; they have a limit per person. P5-14 has to respect that when it works out what is left.
