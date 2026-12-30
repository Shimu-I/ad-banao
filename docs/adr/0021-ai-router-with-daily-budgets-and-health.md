# ADR 0021: AI router with task chains, daily budgets and health

Status: proposed (2026-12-25, agent, task P2-11). Becomes accepted when the owner merges the pull request.

## Context
Every AI service here is a free tier with a small daily limit. A service that was out of quota or down was still asked on every
request, which cost the seller time. The photo check knew only Gemini, and a reply with one wrong key was thrown away.

## Decision
- `AiRouter` (`app/ai/router.py`) holds an ordered provider list per task, from the settings. `run(task, payload, schema)`
  returns the first reply that fits the task's Pydantic schema. One repair call is made for a reply that does not.
- Calls are counted per provider name before they are made. Health is kept per task and provider, so a vision model that
  refuses does not stop the same service from writing text. Both are new at midnight UTC.
- A quota error, or two failures in a row, skips the provider for the rest of the day.
- `generate_copy` stays pure and still takes a list of providers. The app gives it the router's `writers()`: the same
  providers, each behind budget, health and repair. An invented price is judged there, not in the router.
- The photo check asks Cloudflare first and keeps Gemini as the second choice, so a site with only a Gemini key does not lose
  its check.
- OpenRouter's key can also pay for models, so the settings accept only model ids that end in `:free`.
- The app never accepts Meta's licence for the vision model by itself; the owner of the account does.

## Alternatives
- `generate_copy` calling the router directly: the domain layer may not import `app.ai`.
- Counts in PostgreSQL now: that is P5-08 (done, [ADR 0048](0048-ai-calls-counted-in-the-database.md)). P3-09 stores only what each person used ([ADR 0032](0032-daily-ai-allowance-in-the-database.md)).

## Consequences
- A restart forgets the counts, and two copies of the app count separately. The service's own 429 still ends its day.
- HTTP 429 also means "too many this minute", so one busy minute can switch a provider off until midnight UTC. The next one
  in the chain takes over.
- Quotas that reset at another hour (Google: midnight Pacific time) are picked up at the next midnight UTC.
- Product details can now go to OpenRouter and Cloudflare, and small copies of photos to Cloudflare. The privacy page names
  them; its old sentence that photos are not sent to an AI service was already untrue with a Gemini key.
