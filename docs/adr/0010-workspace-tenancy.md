# ADR 0010: Workspaces own all business data

Status: accepted (2026-12-16). Recorded from the agreed data-model plan (tasks P3-03, P2-04).

## Context
Today each brand has a `user_id`, and products and ads belong to a user through their brand. Ownership is checked in
each router, so a forgotten filter in one query would leak another seller's data, and every new table must remember
how to reach its owner. The users include freelancers and small agencies who manage several brands with other people,
which a single-owner model cannot express. Tenant isolation is a product promise (invariant 6) and must be provable for
every route.

## Decision
- A **workspace** owns all business data. Tables: `workspaces` (public id, name, unique slug, phone, default locale,
  created by, timestamps, archived at) and `workspace_members` (workspace, user, role `owner`, `editor` or `viewer`).
- Every business table (brands, products, ads, files, audiences, briefs and their children) gets `workspace_id NOT NULL`.
  Child rows reference their parent through composite foreign keys `(workspace_id, parent_id)` ->
  `parent(workspace_id, id)`, with `UNIQUE(workspace_id, id)` on parents, so the database itself refuses a row whose
  parent is in another workspace.
- Requests carry a `WorkspaceContext`: the workspace named by the `X-Workspace` header (public id), or the user's only
  workspace. Membership and role are checked once, there.
- Every repository method takes `workspace_id`; there is no unscoped query on business data. Another workspace's id
  answers 404, never 403, so ids cannot be probed.
- Migration: expand, backfill one workspace per existing user (that user as owner), then add `NOT NULL` and the
  composite keys; the old ownership columns are dropped in P3-11.
- Proof: `tests/integration/test_tenancy.py` runs every route in the route table across two workspaces and expects 404.

## Alternatives
- **Keep `user_id` ownership.** Simple, but no shared brands or teams, and isolation still depends on each query.
- **A schema or database per tenant.** Strong isolation, but migrations multiply by tenant count and the free Neon plan
  limits databases and storage. Not worth it at this size.
- **PostgreSQL row-level security as the main control.** Enforced in the database, but it depends on a session variable
  set on every pooled connection, does not exist on SQLite (used by the fast test suite), and makes failures harder to
  read. It may be added later as defence in depth on top of scoped repositories.

## Consequences
- Isolation is enforced twice: repositories always filter by workspace, and composite keys stop cross-workspace links.
- Agencies and teams become possible without changing the data model again; roles decide who may edit or approve.
- Every query, unique constraint and index includes `workspace_id`; queries are slightly longer and indexes wider.
- The API gains a workspace context (header or default); the web app must send it once users can belong to several.
- Admin (platform) views are the only code that reads across workspaces, and they are kept separate and audited.
