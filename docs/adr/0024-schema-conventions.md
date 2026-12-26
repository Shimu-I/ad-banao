# ADR 0024: Shared schema conventions: names, public ids, 64-bit ids, JSONB and an updated_at trigger

Status: proposed (2026-12-25, agent, task P3-01). Becomes accepted when the owner merges the pull request.

## Context
P3 rebuilds the schema in many small revisions. That needs constraints that can be found by name, ids that can be shown
outside without counting our rows, and times that stay right when SQL is run by hand. SQLite stays supported for
development without Docker.

## Decision
- **Names** come from a naming convention on the metadata (`app/db/conventions.py`). Alembic applies it to older revisions as
  well, so a new database and an existing one would differ; revision 0016 reads the names that are there and renames them.
- **Public ids** are version 7 UUIDs made in Python (`app/domain/ids.py`) on users, brands, products and ads. The database has a
  random UUID as default, so the previous code can still insert while a deploy is under way. Paths keep the numeric ids for now.
- **Ids** are `bigint` and **JSON** is `jsonb` on PostgreSQL; SQLite keeps `INTEGER` and `JSON`.
- **updated_at**: a trigger advances it on every UPDATE that does not set it. The app sets it itself, and that value is kept, so an
  answer never differs from the stored row. PostgreSQL only. `create_all` adds the same triggers as the migrations.

## Alternatives
- A trigger that always overwrites `updated_at`: the app would return a time that is not the stored one, or read every row again.
- `uuidv7()` of PostgreSQL 18: the hosted database is older, and SQLite has none.
- A package for version 7 UUIDs: ten lines do it, and Python 3.14 has its own.

## Consequences
- JSONB does not keep the order of keys: a product's specs come back in the database's order, not in the order typed.
- JSONB refuses the NUL character (`\u0000`), which `json` let through. A row that holds one stops revision 0018; the rehearsal on a
  copy of production (P8-05) shows whether there is any.
- A data migration that must not count as a change has to switch the trigger off for its own run.
- `ArchiveMixin` exists but no table uses it yet: `archived_at` comes to brands and products in P3-04, whose indexes need it.
