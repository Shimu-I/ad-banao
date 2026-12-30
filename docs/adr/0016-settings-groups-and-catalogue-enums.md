# ADR 0016: Settings in groups with the old names kept; catalogue values as StrEnums

Status: proposed (2026-12-24, agent, task P2-02). Becomes accepted when the owner merges the P2-02 pull request.

## Context
`Settings` was one flat class of 42 fields. Unrelated concerns (database, storage, AI keys, mail, admins) sat side by
side, and every module could read every secret. The fixed product lists (ad sizes, templates, roles, languages,
currencies, copy sources) were repeated as string literals across the domain, rendering, services and routers. Host
settings (Render), `.env` files, docker-compose and the start scripts all use the old environment names, so a rename
must not break them.

## Decision
- `Settings` is composed of `AppSettings, DatabaseSettings, StorageSettings, AiSettings, MailSettings, AuthSettings`
  (attributes `app, database, storage, ai, mail, auth`), each a `BaseSettings` with its own prefix (`APP_`, `DATABASE_`,
  `STORAGE_`, `AI_`, `MAIL_`, `AUTH_`).
- Old environment names keep working. A field whose old name lacks the prefix lists both names in its `validation_alias`
  (`AliasChoices("storage_upload_dir", "upload_dir")`), and the prefixed name wins. Fields whose old name already
  carries the prefix (`DATABASE_URL`, `STORAGE_BACKEND`, `AI_FAKE`, `MAIL_SINK`, ...) need no alias.
- Each group declares `populate_by_name=True` in its own `model_config`, written out in the class so the pydantic mypy
  plugin's `warn_required_dynamic_aliases` gate can see it.
- `Settings(**values)` and attribute reads also accept the old flat names (`Settings(ai_fake=True).groq_model`). The map
  from old name to group and field is derived from the groups' aliases (`Settings.FLAT_NAMES`), so no hand list is kept.
  The attribute fallback is hidden from mypy, so app code that still uses a flat name fails type checking. App code
  reads the groups.
- Providers that tests call with a stand-in (`providers_from_settings`, `vision.judge_photo`) accept the whole
  `Settings` or only its `ai` group.
- `app/domain/catalog.py` defines `AdSize, Template, Role, Language, Currency, CopySource` as `StrEnum`s. Code names
  the member. Stored and transmitted values are unchanged, because a member equals its string. `ROLE_USER`,
  `ROLE_ADMIN` and `ROLES` are removed in favour of `Role`.
- Request and response schemas keep their `Literal[...]` types for now. Swapping them for the enums would change the
  OpenAPI document (inline enums become `$ref` components) and the web app's generated client. That moves with the
  OpenAPI snapshot in P2-14.

## Alternatives
- Rename every environment variable to the prefixed form: breaks Render settings, `.env` files and the start scripts.
- A custom settings source for the old names: works, but the AC asks for `validation_alias`, and it hides the mapping
  away from the fields.
- No flat compatibility in `Settings`: tests and scripts written against the flat class (specified cases such as
  UT-GEN-014 read `settings.groq_model`) would have to be edited.

## Consequences
- Each module can take only the group it needs (`providers_from_settings(settings.ai)`).
- Two ways to name a setting exist for a while. The flat fallback should go when tests and scripts use the groups
  (logged in LEFTOVERS).
- The web app still has its own copies of the lists (TypeScript). They follow the generated client after P2-14.
