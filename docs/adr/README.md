# Architecture decision records

One short file per decision: context, decision, alternatives, consequences. Add a new numbered file when a technical
choice is made, and never rewrite an old one: write a new record that replaces it, and note the replacement here.

| ADR | Decision | Status |
| --- | --- | --- |
| [0001](0001-ad-stored-as-layers.md) | The ad is stored as layers, and the server render is final | Accepted |
| [0002](0002-photo-never-regenerated.md) | The original product photo is never regenerated | Accepted |
| [0003](0003-three-state-results.md) | Every check returns Verified, Issue found or Cannot verify | Accepted |
| [0004](0004-approval-tied-to-content-hash.md) | Approval is tied to a content hash | Replaced by 0011 and 0030 |
| [0005](0005-vite-spa-frontend.md) | Vite single-page app for the frontend | Accepted |
| [0006](0006-archive-not-delete.md) | Archive, do not delete | Accepted |
| [0007](0007-ad-engine-ai-designer.md) | The AI proposes the design, our code renders and checks it | Accepted |
| [0008](0008-production-base-and-early-deployment.md) | Production base first, with automatic deployment | Proposed; its "deploy on every merge" part replaced by 0013, platform choices kept |
| [0009](0009-layered-backend-and-import-contracts.md) | A layered backend, enforced by import contracts | Accepted |
| [0010](0010-workspace-tenancy.md) | Workspaces own all business data | Accepted |
| [0011](0011-immutable-ad-versions.md) | Immutable ad versions; approval belongs to one version | Accepted (replaces 0004) |
| [0012](0012-postgres-job-queue.md) | A PostgreSQL job queue instead of a message broker | Accepted |
| [0013](0013-local-first-single-go-live.md) | Build and verify locally first, go live once at the end | Accepted; amended by 0014 (merged PRs deploy app code) |
| [0014](0014-supabase-gmail-and-deploy-on-merge.md) | Supabase and Gmail replace Neon and Brevo; merged pull requests deploy | Accepted |
| [0015](0015-app-factory-and-per-app-resources.md) | One app factory; each app owns its engine, storage and AI providers | Proposed (P2-01) |
| [0016](0016-settings-groups-and-catalogue-enums.md) | Settings in groups with the old names kept; catalogue values as StrEnums | Proposed (P2-02) |
| [0017](0017-app-errors-and-unit-of-work.md) | Application errors instead of HTTP exceptions; a unit of work that publishes events after commit | Proposed (P2-03) |
| [0018](0018-ad-service-short-transactions.md) | AdService on the request's session in short transactions; activity lines after commit | Proposed (P2-05) |
| [0019](0019-jobs-on-request-and-final-refusals.md) | Clients ask for a job with `Prefer: respond-async`; refusals are never retried | Proposed (P2-08) |
| [0020](0020-rate-limits-in-postgres.md) | Rate limits are fixed windows counted in PostgreSQL | Proposed (P2-09) |
| [0021](0021-ai-router-with-daily-budgets-and-health.md) | AI router with task chains, daily budgets and health | Proposed (P2-11) |
| [0022](0022-readiness-and-error-reports.md) | What readiness checks, and what an error report may contain | Proposed (P2-13) |
| [0023](0023-api-conventions-envelope-cursors-snapshot.md) | One error envelope, cursor pages (admin Users and Activity keep numbered pages) and a reviewed OpenAPI snapshot | Proposed |
| [0024](0024-schema-conventions.md) | Schema conventions: constraint names, public ids, 64-bit ids, JSONB, an updated_at trigger | Proposed (P3-01) |
| [0025](0025-identity-split.md) | Passwords, admin factors and codes leave the users table; idle sessions end; one account per mailbox | Proposed (P3-02) |
| [0026](0026-workspace-roles-and-triggers.md) | Workspace roles, the X-Workspace header and triggers for the previous code | Proposed (P3-03) |
| [0027](0027-catalogue-tables.md) | Details of brands and products in tables, and names the database keeps unique | Proposed (P3-04) |
| [0028](0028-files-catalogue.md) | One row per stored picture and workspace | Proposed (P3-05) |
| [0029](0029-file-clean-up.md) | A daily clean-up that only reports until it is switched on | Proposed (P3-06) |
| [0030](0030-ad-versions-in-practice.md) | How ads became versions | Proposed (P3-07) |
| [0031](0031-check-runs-and-ad-state.md) | Check runs name their rules, and an ad's status is worked out by a view | Proposed (P3-08) |
| [0032](0032-daily-ai-allowance-in-the-database.md) | The daily AI allowance of a person is counted in the database | Proposed (P3-09) |
| [0033](0033-audit-log-and-ad-events.md) | The audit log says who did what to which thing, and ads have events of their own | Proposed (P3-10) |
| [0034](0034-emailed-links-are-stored-tokens.md) | Emailed links carry a random token that is stored as a digest, not a signature | Proposed (P3-14) |
| [0035](0035-signed-picture-links.md) | Pictures in the bucket are shown through signed links that work for five minutes | Proposed (P7-01) |
| [0036](0036-database-backups.md) | A nightly dump of the database goes to a private bucket, with a list of what it must contain | Proposed (P7-04) |
| [0037](0037-dropping-the-old-columns.md) | The old columns and tables go in three revisions that stop before anything is lost | Proposed (P3-11) |
| [0038](0038-frontend-structure-and-eslint.md) | The web app is split into app, features and shared, and ESLint checks the borders | Proposed (P4-01) |
| [0039](0039-design-system-on-native-elements.md) | The design system uses the browser's own elements | Proposed (P4-03) |
| [0040](0040-sign-in-pages-and-route-guards.md) | One cached answer decides who is signed in, and the router checks it before a page opens | Proposed (P4-04) |
| [0041](0041-render-spec-and-server-previews.md) | The renderer describes itself, and the editor shows its pictures | Proposed (P4-06) |
| [0042](0042-editor-reducer.md) | Every change to an ad in the editor goes through one pure reducer | Proposed (P4-07) |
| [0043](0043-one-text-two-fonts.md) | One line of text, two fonts | Proposed (P5-03) |
| [0044](0044-playbook-as-versioned-data.md) | The playbook is versioned data, checked by our own models | Proposed (P5-04) |
| [0045](0045-palettes-in-oklch.md) | Palettes are derived in OKLCH and checked with WCAG | Proposed (P5-05) |
| [0046](0046-brand-profile.md) | The brand profile lives on the brand, and its palette is its first five colours | Proposed (P5-06) |
| [0047](0047-audiences-and-briefs.md) | A brief names its product and one kind of buyers, and free words only fill in its form | Proposed (P5-07) |
| [0048](0048-ai-calls-counted-in-the-database.md) | The AI router counts its calls in the database | Proposed (P5-08) |
| [0049](0049-planner-one-call-then-code.md) | One AI call plans an ad, code checks it and decides the rest | Proposed (P5-10) |
| [0050](0050-designed-ads-have-their-own-compositor.md) | Designed ads have their own compositor and name their design | Proposed (P5-11) |
| [0051](0051-one-price-format-and-post-text-rules.md) | One way to write a price, and rules for the post text | Proposed (P5-12) |
| [0052](0052-backgrounds-library-painter-drawing.md) | A background comes from the library, a painter or the app itself | Proposed (P5-13) |
| [0053](0053-nightly-library-of-backgrounds.md) | The job worker fills the library of backgrounds at the end of the day | Proposed (P5-14) |
| [0054](0054-suggestions-are-not-ads-until-picked.md) | Three suggestions for a brief are not ads until one is picked | Proposed (P5-15) |
| [0055](0055-the-browser-finds-the-outline-the-server-cuts.md) | The browser finds the outline of the product, the server cuts it out of the stored photo | Proposed (P5-16) |
| [0056](0056-rules-as-objects-the-catalogue-decides.md) | Each check is a rule object, and the catalogue decides what it means | Proposed (P6-01) |
| [0057](0057-readability-is-measured-in-the-drawn-picture.md) | Readability is measured while the ad is drawn, and only contrast blocks | Proposed (P6-02) |
| [0058](0058-rules-for-the-offer-and-the-logo.md) | A false discount or an offer that is over blocks; an old logo is advice | Proposed (P6-03) |
| [0059](0059-repairs-are-tried-on-a-copy.md) | A repair is tried on a copy and kept only when fewer problems are left | Proposed (P6-04) |
| [0060](0060-the-browser-reads-the-server-judges.md) | The browser reads the words of an ad back, the server judges what it read | Proposed (P6-05) |
| [0061](0061-the-scorecard-three-colours-and-fix.md) | The scorecard has three colours, and Fix makes a new version | Proposed (P6-07) |
| [0062](0062-the-finished-picture-is-compared-with-the-photo.md) | The product in the finished picture is compared with the seller's photo | Proposed (P6-08) |
| [0063](0063-a-sentence-of-the-server-has-a-code-and-values.md) | A sentence of the server has a code and values, and the page says it | Proposed (P6-09) |
| [0064](0064-the-app-draws-objects-the-ai-paints-light.md) | The app draws the objects of a background, the AI paints only light and texture | Proposed (P6-11) |
| [0065](0065-an-ai-gives-its-opinion-when-asked.md) | An AI gives its opinion on a finished ad when the seller asks | Proposed (P6-12) |

Template (from `docs/agent/STANDARDS.md`):

```markdown
# ADR NNNN: <decision in one line>

Status: proposed | accepted (date, by whom) | replaced by NNNN

## Context       what forces the decision
## Decision      what we do
## Alternatives  what we rejected and why
## Consequences  good, bad, follow-ups (task ids)
```
