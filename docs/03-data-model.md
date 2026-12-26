# Data model

The tables, the ad scene, the rules behind the schema and how to change it. The single source of truth is
`backend/app/db/models.py`; migrations are in `backend/alembic/versions/`.

## Tables

```mermaid
erDiagram
    users ||--o{ user_sessions : "signs in (cascade)"
    users ||--o| user_credentials : "has a password (cascade)"
    users ||--o{ admin_factors : "proves being an admin (cascade)"
    users ||--o{ notifications : "receives (cascade)"
    users ||--o{ issue_reports : "files (set null)"
    users ||--o{ one_time_codes : "is emailed links (cascade)"
    users |o--o{ jobs : "asked for (cascade)"
    users ||--o{ workspace_members : "belongs to (cascade)"
    workspaces ||--o{ workspace_members : "has (cascade)"
    workspaces ||--o{ brands : "owns (restrict)"
    users ||--o{ brands : "made (restrict)"
    users ||--o{ audit_events : "is the actor (set null)"
    workspaces ||--o{ audit_events : "is where it happened (set null)"
    ads ||--o{ ad_events : "has (cascade)"
    ad_versions ||--o{ ad_events : "it happened to (cascade)"
    brands ||--o{ products : "has (restrict)"
    brands ||--o{ brand_colors : "has (cascade)"
    brands ||--o{ brand_traits : "is described by (cascade)"
    brands ||--o{ brand_word_rules : "always or never says (cascade)"
    workspaces ||--o{ files : "keeps (cascade)"
    files |o--o{ users : "is the profile photo of (restrict)"
    files |o--o{ brands : "is the logo of (restrict)"
    files ||--o{ product_images : "is shown by (restrict)"
    products ||--o{ product_images : "has (cascade)"
    products ||--o{ product_features : "has (cascade)"
    products ||--o{ product_claims : "may claim (cascade)"
    products ||--o{ product_specs : "has (cascade)"
    currencies ||--o{ products : "prices (restrict)"
    products ||--o{ ads : "has (restrict)"
    ad_versions ||--o{ verification_runs : "is checked (cascade)"
    verification_runs ||--o{ verification_findings : "contains (cascade)"
    check_rules ||--o{ verification_findings : "is named by (restrict)"
```

| Table | Holds | Key columns |
| --- | --- | --- |
| `users` | Accounts | `public_id`, `email` (unique in any case: `citext`), `canonical_email` (one account per mailbox, may be empty), `platform_role` (`user` or `admin`, CHECK), `status` (`active` or `suspended`, CHECK), `email_verified_at`, `avatar_file_id`, `language` |
| `user_credentials` | Passwords | `user_id` (key, cascade), `password_hash` (scrypt), `changed_at` |
| `admin_factors` | What an admin proves besides the password | `user_id`, `kind` (`secret_word`, CHECK; together the key), `secret_hash` (scrypt), `created_at` |
| `user_sessions` | Sign-in sessions | `token_hash` (SHA-256 of the cookie token), `expires_at` (14 days), `last_seen_at` (written at most once an hour; 7 idle days end the session), `user_agent`, `ip_hash` (needs the session token, so an address cannot be looked up), `admin_verified_at` (made on the admin sign-in page) |
| `one_time_codes` | One email that confirms an address or resets a password | `user_id`, `purpose` (`email_verify` or `password_reset`, CHECK), `token_hash` (the link, SHA-256, unique), `code_hash` (the typed code, SHA-256), `attempts`, `sent_at`, `expires_at` (link 30 min; the code works 10 min after `sent_at`), `consumed_at` (single use) |
| `audit_events` | Who did what to which thing ([ADR 0033](adr/0033-audit-log-and-ad-events.md)) | `occurred_at`, `actor_user_id` (set null), `workspace_id` (set null), `subject_type` (`user`, `brand`, `product`, `ad`, CHECK), `subject_public_id` (no foreign key), `action`, `metadata` (JSON; `detail` is the cleaned text), `request_id`; row-level security on PostgreSQL |
| `ad_events` | The steps of an ad, for product analytics | `ad_id` (cascade), `ad_version_id` (cascade), `event` (`created`, `edited`, `rewritten`, `background_painted`, `reverted`, `checked`, `approved`, `downloaded`, CHECK), `metadata` (JSON), `created_by` (set null), `occurred_at`; row-level security on PostgreSQL |
| `workspaces` | The tenant: it owns brands, products and ads | `public_id`, `name`, `slug` (unique, random for now), `phone`, `default_locale`, `created_by` (set null), `archived_at`; row-level security on PostgreSQL |
| `workspace_members` | Who may work in a workspace | `workspace_id`, `user_id` (together the key), `role` (`owner`, `editor`, `viewer`, CHECK), `joined_at`; row-level security on PostgreSQL |
| `brands` | A seller's brand | `workspace_id`, `user_id` (who made it, until P3-11), `name` (unique among the active ones of a workspace, in any case), `fonts` (JSON), `logo_file_id`, `tone_notes`, `archived_at` |
| `brand_colors` | A brand's colours | `brand_id`, `role` (`primary`, `secondary`, CHECK), `position` (together the key), `hex` (lower case, CHECK) |
| `brand_traits` | Words for a brand's character (written from P5-01) | `brand_id`, `trait` (CHECK; together the key) |
| `brand_word_rules` | Phrases its ads always or never use (written from P5-01) | `brand_id`, `kind` (`always`, `never`, CHECK), `phrase` (together the key) |
| `currencies` | The currencies a price may be in; the rows come with the schema | `code` (key), `symbol`, `minor_units` |
| `products` | One product's facts | `workspace_id`, `brand_id`, `name` (unique among the active ones of a brand, in any case), `description`, `price` (not negative, CHECK), `compare_at_price` (above the price, CHECK; `original_price` in the API), `currency` (BDT), `unit`, `archived_at` |
| `product_images` | A product's pictures | `product_id`, `position` (together the key), `file_id`, `is_primary` (at most one: the original photo) |
| `files` | Every stored picture; the bytes are in the storage | `workspace_id` (empty for profile photos), `kind` (`product_photo`, `logo`, `avatar`, `ad_render`, `background`, `background_library`, `cutout`, CHECK), `storage_key` (unique in a workspace), `sha256`, `mime_type`, `byte_size`, `width`, `height`, `created_by` (set null), `deleted_at` |
| `product_features` | Selling points | `product_id`, `position` (together the key), `text` |
| `product_claims` | What ads may say about the product | `product_id`, `text`, `created_by` (set null), `created_at`; listed by `id` |
| `product_specs` | Facts by name | `product_id`, `key` (together the key), `value` (JSON: text, number or boolean) |
| `ads` | One ad | `workspace_id`, `product_id`, `current_version_id` (one of its own versions; checked at commit), and copies of the current words: `headline`, `caption`, `description`, `language`, `template_name` |
| `ad_versions` | What an ad was after one change; never updated ([ADR 0011](adr/0011-immutable-ad-versions.md), [ADR 0030](adr/0030-ad-versions-in-practice.md)) | `workspace_id`, `ad_id` (cascade), `version_no` (unique per ad), `parent_version_id` (made from), `design_spec_id` (unused until P5), `scene` (JSON), `scene_schema_version`, `renderer_version`, `content_hash`, `copy_source` (CHECK), `created_by`; row-level security on PostgreSQL, like the next three |
| `ad_renders` | The finished picture of a version | `ad_version_id`, `size` (together the key), `file_id` (RESTRICT) |
| `ad_post_texts` | The text to post with a version | `ad_version_id`, `platform` (`facebook`, `whatsapp`, `fbreels`, `igreels`; together the key), `body` |
| `ad_approvals` | Who approved a version | `ad_version_id` (unique), `approved_by`, `approved_at` |
| `check_rules` | What ads are checked for; the rows come with the schema (`app/domain/check_rules.py`) | `code` (key), `module` (`price`, `ocr`, `claims`, `brand`, `integrity`, `quality`, CHECK), `tier` (1 rules, 2 reading the picture back, 3 an AI's opinion), `default_severity`, `blocking`, `description`; row-level security on PostgreSQL, like the next two |
| `verification_runs` | One check run ([ADR 0031](adr/0031-check-runs-and-ad-state.md)) | `ad_version_id` (what was checked, cascade), `ruleset_version` (0 for runs from before P3-08), `outcome` (the worst result, CHECK), `started_at`, `finished_at` |
| `verification_findings` | One result in a run | `run_id` (cascade), `rule_code` (RESTRICT), `result` (`verified`, `issue_found`, `cannot_verify`, CHECK), `severity` (`critical`, `warning`, `suggestion`, CHECK; empty when verified), `message`, `suggestion`, `evidence` (JSON) |
| `v_ad_state` (view) | The status of every ad, worked out when it is read | `ad_id`, `current_version_id`, `state`: `approved` when the current version has an approval, else from its latest run (`verified`, `needs_fix`), else `draft` |
| `pending_signups` | A sign-up waiting for its emailed code (no account yet) | `email`, `password_hash`, `code_hash`, `attempts`, `expires_at` |
| `notifications` | Notices under the bell | `user_id` (cascade), `title` (160), `body` (text, 5000 used), `kind` (`message`, `signup`, `report`), `read_at`; row-level security on PostgreSQL |
| `issue_reports` | A problem reported from the ad maker | `user_id` (set null), `message`, `page`, `status` (`open`, `resolved`), `reply`, `resolved_at` |
| `jobs` | Long work for the job worker ([ADR 0012](adr/0012-postgres-job-queue.md), [ADR 0019](adr/0019-jobs-on-request-and-final-refusals.md)) | `user_id` (cascade; empty for the app's own jobs), `kind` (`ad.generate_copy`, `ad.ai_background`, `ad.render`, `files.gc`), `payload`, `status` (`queued`, `running`, `succeeded`, `failed`, CHECK), `attempts`, `max_attempts`, `run_after`, `locked_by` (the claim), `heartbeat_at`, `result`, `error`, `finished_at` (deleted 7 days later, when the person queues again); row-level security on PostgreSQL |
| `rate_limit_buckets` | Counters of the rate limits ([ADR 0020](adr/0020-rate-limits-in-postgres.md)) | `bucket` (group, kind and a digest, never the address or email), `window_start` (together the key), `count`; deleted after about a day; row-level security on PostgreSQL |
| `ai_usage` | What a person used of a daily AI allowance ([ADR 0032](adr/0032-daily-ai-allowance-in-the-database.md)) | `user_id` (cascade), `day` (UTC), `kind` (`ai_background`, CHECK; together the key), `units` (not negative, CHECK); row-level security on PostgreSQL |
| `stored_files` | Uploaded bytes when `STORAGE_BACKEND=database` | `key`, `content_type`, `data`, `size_bytes` |

Migrations so far: `0001` initial schema, `0002` brand owner, `0003` admin roles and activity, `0004` admin secret
word, `0005` stored files, `0006` ad scene, `0007` email verification, `0008` user avatar, `0009` one-time codes (email links and password reset), `0010` pending sign-ups, `0011` suspension note, `0012` notifications, `0013` issue reports, `0014` jobs, `0015` rate limit buckets, `0016` constraint names, `0017` bigint ids, `0018` JSONB, `0019`-`0021` public ids (add, fill, require), `0022` timestamp defaults, `0023` updated_at trigger, `0024` citext email, `0025` credentials and admin factors, `0026` account role, status and canonical email, `0027` session details, `0028` one-time code columns, `0029` identity backfill, `0030` workspaces, `0031`-`0033` `workspace_id` (add, fill, require), `0034` catalogue tables, `0035` catalogue columns, `0036` catalogue backfill, `0037` catalogue rules, `0038` files and product images, `0039` links to files, `0040` files backfill, `0041` jobs without a person, `0042` ad versions, `0043` links to ad versions, `0044` ad versions backfill, `0045` check rules, runs and findings, `0046` runs backfill, `0047` `v_ad_state`, `0048` `ai_usage`, `0049` audit and ad events, `0050` audit backfill. Production is on `0013` (checked in Supabase on 2026-12-22).

Columns that are still in the database but no longer used, until P3-11 drops them: `users.password_hash`, `admin_secret_hash`, `avatar_path`,
`role`, `is_active` and `email_code_*`, `user_sessions.admin_verified`, `one_time_codes.used_at` and `created_at`,
`brands.primary_colors`, `secondary_colors`, `logo_path` and `is_archived`, `products.image_path`, `image_sha256`, `original_price`, `specs`, `allowed_claims`, `key_features`
and `is_archived`, `ads.scene`, `rendered_image_path`, `content_hash`, `approved_content_hash`, `approved_at` and `status`, and the tables `verification_reports`, `verification_checks` and `activity_events`.

## Rules behind the schema

| Rule | How |
| --- | --- |
| Never lose data by accident | Brands and products are archived (`archived_at`), not deleted; foreign keys to them use RESTRICT ([ADR 0006](adr/0006-archive-not-delete.md)) |
| A workspace never reaches another | `workspace_id` is required on `brands`, `products` and `ads`; composite foreign keys (`workspace_id`, `brand_id`) and (`workspace_id`, `product_id`) refuse a parent from elsewhere; every repository method takes the workspace ([ADR 0010](adr/0010-workspace-tenancy.md), [ADR 0026](adr/0026-workspace-roles-and-triggers.md)) |
| Children go with their parent | Sessions, check runs, findings and the details of brands and products use CASCADE |
| A name is used once | Unique indexes on `lower(name)` for active brands and products; the second of two requests gets a 409 ([ADR 0027](adr/0027-catalogue-tables.md)) |
| A list is changed as a whole | A change of a brand or product locks its row first, because the items are rows of their own |
| Money is exact | `Numeric(12,2)`, never float |
| Enums are portable | Stored as short text, so SQLite and PostgreSQL behave the same and a new value needs no `ALTER TYPE` |
| Flexible facts | JSON columns (`jsonb` on PostgreSQL, which does not keep key order) for fonts, spec values and evidence |
| Secrets are not recoverable | Passwords and the admin secret word are salted scrypt hashes; session tokens and email codes are stored as SHA-256 |
| Times are UTC | Every timestamp has a time zone |
| Row numbers stay inside | `users`, `brands`, `products` and `ads` have a `public_id` (UUID version 7, unique); paths still use the numeric `id` ([ADR 0024](adr/0024-schema-conventions.md)) |
| `updated_at` is always right | The app sets it; on PostgreSQL a trigger advances it for any UPDATE that does not |
| Constraints have predictable names | `pk_`, `fk_`, `uq_`, `ck_` and `ix_` plus table and columns, from the naming convention in `app/db/conventions.py` |
| Ids do not run out | `bigint` on PostgreSQL |
| An approval covers one exact ad | Versions are never updated; a check and an approval name one version, and an edit adds the next ([ADR 0030](adr/0030-ad-versions-in-practice.md)) |
| A file in use stays | Links to `files` use RESTRICT, and carry the workspace, so a file from another one is refused ([ADR 0028](adr/0028-files-catalogue.md)) |
| An ad's status cannot be wrong | It is not stored: the view `v_ad_state` works it out, with the reader's rights on PostgreSQL so that row-level security holds ([ADR 0031](adr/0031-check-runs-and-ad-state.md)) |
| Unused pictures go, used ones never | The daily job `files.gc` looks at rows, ads and the age of the bytes; it only reports unless `STORAGE_GC_DELETE=true` ([ADR 0029](adr/0029-file-clean-up.md)) |
| The original photo is provable | Its SHA-256 is stored in `files` ([ADR 0002](adr/0002-photo-never-regenerated.md)) |

## The ad scene

The scene (`ad_versions.scene`, read by `app/rendering/scene.py`) is what the renderer draws and the checks read. The photo is
referenced, never embedded; its bytes are only cropped for display.

| Field | Meaning |
| --- | --- |
| `headline`, `tagline`, `cta` | The ad words |
| `price`, `original_price`, `unit` | Formatted from the product facts (for example `৳285`); the original price is shown struck through |
| `brand_name`, logo | From the brand; without a logo no brand tag is drawn |
| `size` | `fb` 1200x630, `ig` 1080x1080, `story` 1080x1920, `banner` 1200x300 |
| `template` | `forest`, `cream`, `sunrise`, `midnight`, `sage` (background, text and accent colours) |
| `layout` | The user's own placement of each part, as percentages of the canvas |
| background | A plain template colour, a built-in picture, or an AI-painted backdrop |

The content hash is the SHA-256 of the scene JSON plus the rendered PNG (`content_hash` in `app/domain/ads.py`). It tags the
picture for browsers and names what a job made; approval follows the version, not the hash.

## Working with the database

```bash
make db-up        # PostgreSQL 19 in Docker
make migrate      # create or upgrade the tables
make db-viewer    # Adminer on http://localhost:8080 (server db, user/password/database adbanao)
```

`DATABASE_URL=postgresql://adbanao:adbanao@localhost:5432/adbanao` in `.env` uses the Docker database. The URL helper
accepts `postgres://` and `postgresql://` as Supabase gives them. Never run `docker compose down -v`: it deletes the data.

## Changing the schema

1. Edit the model in `models.py`. Use `PrimaryKey`, `JSON_DOCUMENT` and the mixins from `app/db/conventions.py`; name a CHECK by its
   last part only (`name="status"`). A new table with `updated_at` needs `create_updated_at_trigger` in its migration.
2. From `backend/`: `alembic revision --autogenerate -m "short description"`.
3. Read the generated file and fix what autogenerate misses (renames look like a drop and an add).
   On SQLite, a revision that rebuilds `brands`, `products` or `ads` (`batch_alter_table`) calls `drop_workspace_triggers` first
   and `create_workspace_triggers` last (`app/db/workspace_triggers.py`), and drops and recreates the index on `lower(name)`.
4. `make migrate`, then test the way back with `alembic downgrade -1`, then `make test`. The migration test builds a
   fresh database from the migrations and fails if it differs from the models.
5. Model and migration go in the same pull request. Never edit a merged migration; add a new one.
6. A migration must work with the previous code too (add columns nullable or with a default; drop a column only after no
   code uses it), because the container migrates before the new code serves.

The full table-by-table walkthrough and the story-style explanation are in the archive:
[19-database.md](archive/19-database.md), [24-database-story.md](archive/24-database-story.md).
