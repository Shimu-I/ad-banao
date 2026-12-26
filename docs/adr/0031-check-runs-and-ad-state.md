# ADR 0031: Check runs name their rules, and an ad's status is worked out by a view

Status: proposed (2026-12-26, agent, task P3-08). Becomes accepted when the owner merges the pull request.

## Context
`ads.status` was written by every use case that edits, checks or approves, so it could disagree with the approval and the checks it summarised.
A check result named only the part of the ad it looked at, not the rule, and nothing said which rules a run had used. The rule engine (P6-01) needs both.

## Decision
- **The status is not stored.** The view `v_ad_state` says `approved` when the current version has an approval; otherwise its latest run decides
  (`verified`, `needs_fix`), and without a run, or when something could not be verified, it is `draft`. `Ad.status` reads the view; setting it stores nothing.
- **The view asks with the reader's rights** (`security_invoker`, PostgreSQL 15 or newer). A view normally uses its owner's rights and would show every
  workspace's ads to the roles that row-level security keeps out.
- **A run belongs to one version** and keeps its outcome. Each finding names a rule of `check_rules`, whose rows come with the schema.
- **Four rules today, one per part of the ad** (`price_matches`, `claims_supported`, `brand_name_matches`, `photo_unchanged`), all blocking, which is how
  approval already worked. `ruleset_version` goes up whenever a rule is added, removed or decides differently.
- **Old reports became runs with the same number**, ruleset version 0. A report of content that is gone has no version, so it has no run.
- **Old tables and `ads.status`** stay until P3-11, unused.

## Alternatives
- A trigger that keeps `ads.status` right: three tables to watch, and a second version of the rules for SQLite.
- Working the status out in Python: SQL that filters by it (the gallery of P4) would need its own copy.
- A rule for each kind of claim problem: the finding's evidence already says which; P6-03 can split the rule.

## Consequences
- A list of ads asks the view once per ad, inside the same statement. An index on the version and run number serves it.
- An ad whose only report was of content that is gone now says "not checked yet" instead of showing that old report.
- On SQLite a migration that rebuilds `ads`, `ad_approvals` or `verification_runs` must drop the view first and create it again.
- The downgrade writes the status back and copies new runs into the old tables.
- What the old server writes to the old tables during the deploy is not seen by the new one, as in ADR 0027.
