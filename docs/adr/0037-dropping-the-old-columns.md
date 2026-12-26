# ADR 0037: The old columns and tables go in three revisions that stop before anything is lost

Status: proposed (2026-12-27, agent, task P3-11). Becomes accepted when the owner merges the pull request.

## Context
P3-02 to P3-10 moved accounts, catalogue, pictures, ads, checks and the activity log to new places and left the old ones unused, so that
each step could be taken back. Two sources for one fact drift apart, and an old password hash should not stay for ever.

## Decision
- **0051** drops the old columns of accounts, sessions and codes, **0052** those of brands and products with the workspace triggers, **0053** those of
  ads and the tables `verification_reports`, `verification_checks` and `activity_events`.
- **They refuse to run**, and drop nothing more, when a password is only in the old column, an ad has no version, or an ad has words that its version
  does not. Other old values are not compared: the app stopped writing them, so a logo or claim that was removed since would look like a loss.
- **Every ad has a version:** `ads.current_version_id` is required. An ad and its first version need each other, so the ad is stored with 0 first; the
  database checks the link at the commit and refuses an ad that is left without one.
- **The words of an ad** are read from its version. The owner of a workspace, not a column of the brand, says whose brand it is in the admin console;
  of several owners it is the oldest account.
- **The photo bytes stay** in `stored_files` (the owner's decision, 2026-12-27): online the bucket is not in use yet, and they are the only copy. P8-15
  removes them.
- **Downgrade:** makes the same columns, indexes and triggers again, and fills the brand's person and the ad's words, which the code of 0050 reads. The
  downgrades of 0050 to 0029 fill the rest from the new tables.

## Alternatives
- One revision: a refusal would not say which part is the problem, and the file would be hard to review.
- `current_version_id` optional for ever: every reader would have to handle an ad that shows nothing.

## Consequences
- Gone for good, except in a backup (`make backup` first, docs/07-operations.md): earlier prices that were not above the price, colours that were not
  colours, check reports of content that was edited away before P3-07, and old passwords that were changed since.
- Code from before P3 cannot run on this schema. While a deploy migrates, the old server answers with errors until the new one takes over (P8-06).
- An ad in a backup file without a design keeps its picture but not its words. The app never wrote such a file.
- The nightly dump can stay above 50 MB until P8-15 (ADR 0036).
