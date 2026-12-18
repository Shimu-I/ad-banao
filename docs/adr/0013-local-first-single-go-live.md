# ADR 0013: Build and verify locally first, go live once at the end

Status: **accepted** (2026-12-16, decided by the project owner). Replaces the "deploy on every merge from the first day" part
of [ADR 0008](0008-production-base-and-early-deployment.md); its platform choices stay.

## Context
ADR 0008 aimed for early, automatic deployment so that every merge reached the live site. In P0 the work that needed the live
site (live AI smoke, live memory check, live rehearsal) blocked tasks that were otherwise finished, and every later phase
mixed building with production steps (Render settings, Neon branches, GitHub Pages, uptime monitors, a pushed tag). The owner
wants to finish the project on the local stack first and deploy once it is complete.

## Decision
- Phases P0-P7 are built and verified on the local stack only: SQLite and a local PostgreSQL container, MinIO for S3,
  a 512 MB container for memory and load checks, the local ZAP scan, fake providers in tests and real keys in `.env` for
  manual AI checks.
- Everything that needs production or a remote service's live state moves to a new final phase, P8 (Go live): GitHub CI and
  branch protection, Renovate, key rotation, Render and Neon settings, the production data rehearsal and migration, live
  smoke and memory checks, monitoring, nightly backups, GitHub Pages and the v1.0.0 tag.
- Render deploys `step-01-repo-setup` when CI passes, so nothing is pushed to that branch before P8 (or auto-deploy is off).
- "Works on the deployed app" in the definition of done becomes "works on the local stack"; the deployed check for every
  task is done once, in P8-13.

## Consequences
- Tasks no longer block on deployment; each phase can finish with local evidence.
- The live site keeps running today's old code until P8. Its AI text falls back to basic until the Render model settings
  change (an environment change, which the owner can make at any time without deploying new code).
- Production meets all schema changes at once, not one migration per merge. The risk is reduced by rehearsing the whole
  chain on a Neon branch of production (P8-05) and keeping a tested rollback.
- CI on GitHub is not proven during development; local `make verify` must run the same commands CI runs, and P8-02 confirms
  them on GitHub.
- Problems that appear only on the free hosting (cold starts, memory, network) are found late; the 512 MB container checks
  in P0-06 and P7-06 approximate them locally.
