# ADR 0026: Workspace roles, the X-Workspace header and triggers for the previous code

Status: proposed (2026-12-25, agent, task P3-03). Becomes accepted when the owner merges the pull request.

## Context
ADR 0010 decided that workspaces own all business data. It left open what each role may do, how a request gets its workspace when
there is none, and how the code before P3-03 keeps working while `workspace_id` is required: the container migrates before the new
code serves, and the old code writes brands without a workspace.

## Decision
- **Roles** (editors approving, and viewers downloading ads and backups, confirmed by the owner on 2026-12-25):

| | owner | editor | viewer |
| --- | --- | --- | --- |
| Read brands, products and ads; download an approved ad; download a backup | yes | yes | yes |
| Create, change, archive, restore, upload, use the AI, check, approve, restore a backup | yes | yes | no (403) |
| Delete their own account | yes, and the workspace goes with it; refused while others are members | yes, their work stays | yes |

- **The method decides, not the route:** one dependency, `get_workspace`, needs a role that may change things for every request that is
  not a `GET`. A new route is safe without anybody remembering a check.
- **Finding the workspace:** the one `X-Workspace` names, else the person's only one, else 400 `workspace_required`. Sign-up opens a
  workspace; an account made another way gets one with its first request.
- **The unit of work carries the workspace id.** Services ask it (`scope`) and pass it to every repository method. Brands, products and
  ads have their own repository base without an unscoped `get`.
- **Triggers for the previous code:** an INSERT that names no workspace gets the one its owner, brand or product has. They go in
  P3-11, together with `brands.user_id`.

## Alternatives
- `workspace_id` optional until P3-11: a forgotten workspace would be stored and then be invisible to everybody.
- A role check per route: easy to forget, and the test would be the only guard.
- Only owners approve: safer for agencies, but a shop with one helper could not work while the owner is away.

## Consequences
- The database refuses a row without a workspace or with a parent from another one.
- Every request on business data runs one more small query (the memberships).
- SQLite loses triggers when a table is rebuilt, so later revisions there drop and recreate them.
- Follow-ups: managing members, and the header in the API contract and the web app (no task yet).
