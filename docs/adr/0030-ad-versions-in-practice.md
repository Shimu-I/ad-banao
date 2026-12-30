# ADR 0030: How ads became versions

Status: proposed (2026-12-26, agent, task P3-07). Becomes accepted when the owner merges the pull request.

## Context
[ADR 0011](0011-immutable-ad-versions.md) decided that every edit adds an ad version and that an approval belongs to one of them. It left open
what a check covers until P3-08, how going back works, what keeps two edits apart, and what happens to the old columns.

## Decision
- **One way to change an ad:** `add_version` (`app/services/ad_versions.py`) adds the version, makes it the current one and sets the ad to draft.
  A stored version cannot be changed: the model refuses the update.
- **A check covers one version.** `verification_reports.ad_version_id` says which. Comparing content is not enough: after going back, the content
  equals an older version that was checked, but product facts may have changed since.
- **Going back** (`POST /ads/{id}/versions/{version_no}/revert`) copies the scene and the stored picture into a new version. It draws nothing, and
  needs a new check and approval. The history says from which version each one was made.
- **An approval is a row.** A later check that finds a problem in an approved version deletes it; the activity log keeps the line.
- **Two edits at one moment:** the ad's row is locked first, by a statement of its own, so the second request sees the new version and gets a 409.
- **The database helps:** versions and pictures carry the workspace in their foreign keys, and the current version must be one of the ad's own.
- **Post texts** stay in the scene, which is what the API returns, and get a row per platform we know. Versions never change, so the two cannot differ.
- **A replaced photo, logo or profile photo is marked as deleted** when nothing shows it any more, history included. The clean-up of
  [ADR 0029](0029-file-clean-up.md) deletes it a week later, once it is switched on.
- **Old columns** (`scene`, `rendered_image_path`, `content_hash`, `approved_content_hash`, `approved_at`) stay until P3-11, unused. The words and the
  template on `ads` stay in step with the current version. `ads.status` is used until P3-08.

## Alternatives
- Comparing content hashes for approval too: going back would bring an old approval back to life, against invariant 2.
- Drawing again when going back: slower, and the picture could differ from the one the person chose.
- A trigger that refuses updates in the database: it must allow `created_by` to be emptied when an account is deleted, and SQLite needs another one.

## Consequences
- Every automatic save is a version, so the history of one ad can be long. It comes in pages; nothing is pruned yet.
- A photo that any version of an ad shows is never deleted while the ad exists.
- The migration cannot know how often an ad was edited: every ad starts at version 1, made and approved by the owner of its brand.
- The downgrade puts the current version back on the ad and deletes the history.
- What the old server writes to ads during the deploy is not seen by the new one, as in ADR 0027.
- A backup holds the current version only.
