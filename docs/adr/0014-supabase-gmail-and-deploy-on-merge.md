# ADR 0014: Supabase and Gmail replace Neon and Brevo; merged pull requests deploy

Status: **accepted** (2026-12-24, decided by the project owner). The database, mail and deploy-on-merge parts were already
in use; the owner confirmed Supabase Storage (free plan) for object storage the same day. Amends [ADR 0008](0008-production-base-and-early-deployment.md) and [ADR 0013](0013-local-first-single-go-live.md).

## Context
The phase plan was written for Neon (database, object storage, branches for rehearsals) and Brevo (mail). In December 2026
the live database moved to Supabase (render.yaml, docs/02-architecture.md, #178), mail moved to a free Gmail account sent
through a Google Apps Script or SMTP because Render's free plan blocks SMTP ports (backend/app/core/config.py, #166), and from
2026-12-20 work lands through pull requests that Render deploys once CI passes. ADR 0013 still said nothing reaches
production before P8.

## Decision
- Database: PostgreSQL on Supabase's free plan (Singapore) in production; PostgreSQL locally and in CI.
- Mail: the Gmail Apps Script first, Gmail SMTP second; Mailjet and Brevo stay as optional fallbacks.
- Object storage: Supabase Storage through its S3-compatible API, free and with no card (invariant 7).
  Cloudflare R2, which `backend/app/storage/s3.py` names, needs a payment method on the account, so it is not the target.
  MinIO stays the local S3 for tests.
- Rehearsals: Supabase's free plan has no database branches, so the production data rehearsal (P8-05) and backup drills
  restore a production dump into local Postgres or into a second free Supabase project.
- Deploys: a merged pull request deploys the app code. Schema changes from P3 (expand, backfill, contract) still reach
  production once, in P8-06, after the P8-05 rehearsal.

## Alternatives
- Keep Neon: rejected by the owner (moved in December 2026).
- Cloudflare R2: needs a card on file.
- Keep the database backend for files online: rows grow with every image; P3-11 drops stored_files bytes.
- Provider settings editable at runtime from the admin console (encrypted secrets in the database, test-before-save,
  live storage switch with a copy job), including paid providers: deferred by the owner on 2026-12-24 because it would
  change invariant 7 and add `cryptography` to production. The S3 adapter already takes any S3-compatible endpoint from
  settings, so a later switch is a settings change plus the P7-01 blob copy; revisit with a new ADR if wanted.

## Consequences
- Ledger and phase files updated on 2026-12-24: P3-14, P7-01, P8-03, P8-04, P8-05, P8-06, P8-11 no longer name Neon or Brevo.
- `backend/app/storage/s3.py` docstrings and settings comments must name Supabase Storage (P7-01).
- The live site runs recent code before P8; its database schema is still the old one until P8-06, so every merged change
  must keep working on the current production schema (the expand/contract rule in P3 already requires this).
