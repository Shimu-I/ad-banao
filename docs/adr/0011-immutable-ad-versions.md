# ADR 0011: Immutable ad versions; approval belongs to one version

Status: accepted (2026-12-16). Recorded from the agreed data-model plan (task P3-07). Replaces
[ADR 0004](0004-approval-tied-to-content-hash.md) when P3-07 is done.

## Context
ADR 0004 stores the approval on the ad as `approved_content_hash`, valid while the ad's current content hash matches.
That blocks exporting an edited ad, but the ad row is overwritten on every edit: there is no history, nobody can see
which exact words and picture were approved, undo needs special handling, and checks, renders and post texts cannot point
at the content they belong to. Invariant 2 says approval belongs to one immutable version of an ad.

## Decision
- Every edit inserts an **ad version** and never changes an existing one. `ad_versions`: public id, ad, `version_no`
  (unique per ad), parent version, optional design spec, scene (JSONB), scene schema version, renderer version, content
  hash, copy source, created by, created at.
- Each version has its renders (`ad_renders`: one per size, pointing to a stored file) and post texts
  (`ad_post_texts`: one per platform). Verification runs point at the version they checked (P3-08).
- `ads.current_version_id` points at the latest version (foreign key `DEFERRABLE INITIALLY DEFERRED`, so an ad and its
  first version can be created in one transaction).
- **Approval** is a row in `ad_approvals` for one version (unique per version), with who approved it and when. Approve
  targets the current version and is refused unless its latest verification run is current and passed.
- Download serves only an approved current version. Editing after approval creates a new, unapproved version.
- Undo and revert create a new version copied from an older one; history is never rewritten. `GET /ads/{id}/versions`
  lists the history.
- Migration: backfill version 1 from each existing ad; the content-hash columns become unused and are dropped in P3-11.

## Alternatives
- **Keep the content hash on the ad (ADR 0004).** Already built and correct for blocking export, but it keeps no history
  and cannot show what was approved.
- **Event sourcing for ads.** Full history by construction, but every read rebuilds state from events; too heavy for the
  team and the free database.
- **Copy the whole ad row on each edit.** Gives history, but mixes identity (the ad) with content (a version) and makes
  "current" ambiguous.

## Consequences
- An approval always names exact content; an approved version can be shown, compared and downloaded later.
- Checks, renders and post texts attach to a version, so a stale report can never approve new content.
- Storage grows with every edit (scene JSON and renders per version). Renders are stored under their content hash, so
  identical pictures are kept once; old versions can be pruned later if the free database fills.
- More tables and joins on the ad screens; the current version must be loaded with the ad (eager loading).
- Approval and download tests move from hash comparison to version rows (catalogue cases for approval by version).
