# ADR 0027: Details of brands and products in tables, and names the database keeps unique

Status: proposed (2026-12-25, agent, task P3-04). Becomes accepted when the owner merges the pull request.

## Context
Colours, claims, features and specs were JSON lists on `brands` and `products`, so the database could not check them. A name was
checked in Python only, and two requests at the same moment could both pass (REG-006). The task names the tables and rules; it left
open how the API keeps its shape, what happens to rows the new rules refuse, and what the previous code does meanwhile.

## Decision
- **One table per list**, reached through its brand or product (no `workspace_id` of its own) and deleted with it. The models keep
  `primary_colors`, `key_features`, `specs` and so on as properties, so the API, the checks and the prompts did not change.
- **Colours** are stored in lower case and shown in upper case, as before. **Spec values** are JSON, so `5`, `"5"` and `true` stay
  apart. **Claims** are listed by id; one that stays keeps who allowed it and when.
- **Unique names** are partial indexes on `lower(name)` where `archived_at` is empty. `is_archived` is a property of `archived_at`.
- **`compare_at_price`** replaces `original_price`, which stays its name in the API. An original price equal to the price is now
  refused with 422 (owner's decision): it showed a discount of nothing.
- **Rows that break a rule already** (owner's decision for the names): the newer of two active rows with one name becomes
  "Name (2)", also when a backup is restored. An original price that is not above the price, and text that is no colour, are not carried
  over. A currency code we do not know gets a row in `currencies`, so no price changes its meaning.
- **A change of a brand or product locks its row first.** Otherwise two changes of one list at the same moment would leave a mixture.
- **Old columns** stay until P3-11; the app no longer reads or writes them, as in ADR 0025. The downgrade of 0036 copies the current
  values back.

## Alternatives
- Writing old and new columns side by side: two places for one fact, for a deploy window of about a minute.
- Archiving the newer duplicate, or stopping the migration: the owner would miss a brand, or the deploy would wait for handwork.
- A CHECK with a regular expression for colours: SQLite has none, so the rule is written with `ltrim`.
- A CHECK on currency codes in place of the foreign key: symbols and decimals would still need a home.

## Consequences
- A list of brands costs one more statement and a list of products three more, however long the list is.
- What the old server writes to these lists during the deploy is not seen by the new one. It can also fail to save a price raised
  above the original price that the migration copied.
- A renamed brand no longer matches the name on its older ads: checking such an ad again reports it.
- Renames are not undone by a downgrade. The migration logs the row ids.
- `brand_traits` and `brand_word_rules` are empty until P5-01. The eight traits are a first proposal; other words need a migration.
- SQLite loses an index on an expression when its table is rebuilt: later revisions there drop and recreate the two name indexes.
