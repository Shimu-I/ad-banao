# Phase prompts

Paste one prompt to start a phase. Use "Resume" for every later session in the same phase. Each prompt assumes the agent pack
(CLAUDE.md, docs/agent/*) is committed to the repository.

## Resume (any phase)
```
Resume AdBanao work. Follow CLAUDE.md's work protocol exactly: read docs/agent/STATE.md, take the active task (or the next
todo whose deps are done), read only that task's section in docs/agent/phases/. Implement it to its acceptance criteria,
follow docs/agent/TESTING.md (catalogue cases first, `make verify-fast` while working, `make verify` before commit, e2e/security
when required, read only reports/summary.md), update TASKS.md and STATE.md in the same commit, and push to `agent/work` (its one draft PR; never a new branch or PR). Stop and ask before anything listed in
CLAUDE.md step 8. When the task is done, report: task id, commits and the draft PR link, what changed, how verified, next task.
```

## P0 — Demo stabilisation
```
Start phase P0 (demo on 17 Dec). Read CLAUDE.md, docs/agent/STATE.md and docs/agent/phases/P0.md.
Do P0-01, P0-03, P0-05 first (independent), then P0-04, P0-02, P0-06, then the evaluator test evidence: P0-08 Postman,
P0-09 Selenium smoke, P0-10 `make demo-tests`. Implement the P0* cases in docs/testing/ exactly as written. Smallest safe changes only: no refactors, no renames,
no new runtime dependencies (test-only dev dependencies for Newman and Selenium are allowed). Each task: tests first, `make test` and web tests green, one PR per task. For anything needing Render
settings or real API keys, tell me exactly what to set; never print or commit secrets. Finish by producing the P0-07
rehearsal checklist with each item's status.
```

## P1 — Engineering baseline
```
Start phase P1. Read CLAUDE.md, docs/agent/phases/P1.md and docs/agent/STANDARDS.md sections 2, 7, 10.
Goal: every tool-checkable standard and the full test system enforced in CI before any refactor. Order: P1-01, P1-10, P1-02,
P1-11 (catalogue + traceability), P1-12 (verify runner), P1-13 (fixtures and fakes), then P1-03..P1-08, P1-14..P1-17,
P1-19, P1-18 (evidence site), P1-09 last. Implement catalogue cases exactly; never change an Expected column. When a gate exposes existing violations, fix small ones and add task-tagged ignores for large
ones (the ignore lists may only shrink later). Apply `ruff format` in its own commit with no other change. Docs consolidation
(P1-07) moves files to docs/archive/ instead of deleting them. Report the final ignore lists with their owning task ids.
```

## P2 — Backend architecture refactor
```
Start phase P2. Read CLAUDE.md, docs/agent/phases/P2.md, STANDARDS.md sections 1, 3, 5, 6 and ADR-0009/0012.
Refactor to api -> services -> (domain, repositories, providers, ai, jobs) without changing public API behaviour: the existing
integration tests are the oracle and must stay green on PostgreSQL after every PR. Order: P2-01, P2-02, P2-03, P2-04, then
P2-05/06/07, P2-11, P2-08, P2-09, P2-10, P2-12, P2-13, P2-14. Add query-count tests before fixing N+1 queries. Move code,
don't rewrite working domain logic. Remove each import-linter ignore as its task lands. Report router line counts at the end.
```

## P3 — Data model migration
```
Start phase P3. Read CLAUDE.md, docs/agent/phases/P3.md, docs/03-data-model.md, STANDARDS.md section 4, ADR-0010/0011.
Use expand -> backfill -> switch -> contract. One concern per Alembic revision, each with a tested downgrade; backfills
idempotent and batched. Rehearse every migration on local Postgres with production-shaped seed data (local first, ADR 0013);
the rehearsal on a Neon branch of production happens once, in P8-05. Never run destructive steps (P3-11) without my explicit approval and a verified
backup. Write the cross-tenant test suite (P3-03) before switching repositories. Report each migration's up/down timings.
Then authentication (P3-13, P3-14): genuine email policy, verification v2 and password reset (Google sign-in with PKCE, state
and nonce, and safe account linking are P8-16 and P8-17). Every EMAIL and SEC-AUTHN/SESS/EMAIL case must pass (OAUTH moved to P8),
and `make verify-security` must be clean before each auth PR. Tell me exactly which Google Cloud and Brevo settings to create;
never ask me to paste secrets into chat.
```

## P4 — Frontend rebuild
```
Start phase P4. Read CLAUDE.md, docs/agent/phases/P4.md, STANDARDS.md section 9.
Strangler pattern: replace one legacy page per PR with a typed React feature module and delete that page's legacy files in the
same PR. Start with P4-01, P4-02, P4-03, then P4-04 (auth) and P4-06 (render spec, removes the duplicated renderer) before the
editor (P4-07). Business logic goes in hooks or pure modules with unit tests; components stay presentational. No any,
no @ts-nocheck, no innerHTML. Every new string in en and bn. Show me a screenshot of each new page in light and dark mode.
```

## P5 — Creative engine
```
Start phase P5. Read CLAUDE.md, docs/agent/phases/P5.md and the team doc "AdBanao: creative intelligence plan" summary
(docs/05-ai-engine.md). The LLM decides, code draws, the image model paints only the background; one LLM call per ad; every AI
step has a rules-only fallback that produces a good ad. Build in this order: P5-03 playbook, P5-05 Bangla, P5-07 palette,
P5-04 planner, P5-06 archetypes, P5-08/09 backgrounds, P5-01/02 brief UI, P5-10 variants, P5-11 cutout, P5-12 post text.
Use the AI router only; tests use fakes. Run the 50-brief harness after P5-04 and P5-06 and report validity and latency.
```

## P6 — Critic and trust
```
Start phase P6. Read CLAUDE.md and docs/agent/phases/P6.md. Implement the rule engine first (P6-01), then readability and fact
rules with fixtures for pass and fail cases, then auto-fix (max 2 rounds), then the scorecard UI and approval gate. Tier 2
(OCR) runs in the browser; tier 3 (vision) is advisory and quota-bound. A blocking finding must make approval impossible on the
server, not only in the UI. Finish with the evaluation harness (P6-09) and report blocking and auto-fix rates.
```

## P7 — Production hardening and release
```
Start phase P7. Read CLAUDE.md and docs/agent/phases/P7.md. Everything runs on the local stack (ADR 0013). Do P7-01 (object
storage, local MinIO) first with a verified, idempotent copy of all blobs; then backups and a timed restore drill (P7-04) before allowing P3-11 contraction. Then monitoring, load test on a
512 MB container (report p95, errors, peak RSS), complete the Selenium and Postman suites to 100% of the catalogue,
privacy/erasure, the ASVS security review (0 known high/critical) and web performance budgets. End with the release-candidate
and go-live checklists for P8.
```

## P8 — Go live
```
Start phase P8. Read CLAUDE.md, docs/adr/0013-local-first-single-go-live.md and docs/agent/phases/P8.md. Go in order
P8-01..P8-14. Before each step that pushes, deploys, changes Render/Neon/GitHub settings or touches production data, tell me
exactly what will happen and wait for my explicit go; I do the settings myself unless I say otherwise. Never print or commit
keys. Rehearse the whole migration chain on a Neon branch of production (P8-05) and wait for my confirmation before P8-06.
After the deploy, run the live checks (P8-07..P8-12) and the live sweep of every done task (P8-13), then prepare the v1.0.0
tag for me (P8-14).
```
