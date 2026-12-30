# ADR 0028: One row per stored picture and workspace

Status: proposed (2026-12-25, agent, task P3-05). Becomes accepted when the owner merges the pull request.

## Context
People, brands, products and ads named their pictures by storage key, in five places. Nothing could tell which stored files are in
use, or whose they are, so nothing could be cleaned up safely (P3-06). P3-05 names the table `files`; it leaves open what happens when
two workspaces upload the same picture, whose a profile photo is, and how "bytes first, then the row in the same unit of work" fits the
rule that storage is never called inside a transaction (ADR 0018).

## Decision
- **A row per workspace and key.** Keys are made from the content, so two workspaces with one photo share the bytes. The task asks for a
  unique `storage_key`; it is unique **within a workspace** instead
  (owner's decision, 2026-12-25). One shared row would belong to whoever came first.
- **Profile photos** have no workspace: `created_by` says whose they are, because a person can be a member of several.
- **`StorageService` stores the bytes with no transaction open** and returns a description. The use case registers it in the unit of work
  that uses it. If that fails, bytes without a row stay behind for P3-06; a row never points at nothing.
- **Links:** `brands.logo_file_id` and `product_images` carry the workspace in their foreign key, so a file from another one is refused.
  They use RESTRICT, like `users.avatar_file_id`: a file in use cannot be deleted.
- **`product_images`** has at most one primary picture, the original photo that ads show.
- **Drawn ads and painted backgrounds** get a row too. The ad itself keeps naming them by key until P3-07.
- **A replaced picture keeps its row**, because an older ad may still show it.
- **Old columns** (`avatar_path`, `logo_path`, `image_path`, `image_sha256`) stay until P3-11, unused, as in ADR 0025. The API keeps the
  names.

## Alternatives
- A key with the workspace in it: every photo in two workspaces would be stored twice, and backups could not name pictures the same.
- Registering first and storing after: a crash in between would leave a row whose picture is missing.
- Deleting a replaced picture at once: ads drawn from it could not be drawn or checked again.

## Consequences
- Deleting an account now also removes drawings that no ad shows any more.
- The migration does not open pictures: width and height are empty for old files, and the size too unless the bytes are in the database.
- Bytes may be deleted only when no row of **any** workspace has the key (P3-06).
- A picture uploaded to the old server while the new one starts is stored, but not linked.
- `users`, `files` and `workspaces` link to each other in a circle, so two of those foreign keys are added after the tables exist.
