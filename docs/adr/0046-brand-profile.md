# ADR 0046: The brand profile lives on the brand, and its palette is its first five colours

Status: proposed (2026-12-30, agent, task P5-06). Becomes accepted when the owner merges the pull request.

## Context
The planner (P5-10) needs to know what a brand stands for, how its ads look and speak, which words it wants or forbids, and how buyers reach it. P3-04 made
tables for traits and word rules. Brands already had two lists of up to 12 colours, a list of font names that no ad uses, and tone notes.

## Decision
- Single values are columns of `brands` (0054): `vision`, `style_text`, `type_pair`, `whatsapp`, `page_name`, `delivery_area`. Traits and word rules use their
  tables from P3-04; both have no order, so traits come in the order of the enum and phrases by the alphabet.
- The palette is not stored. It is the first five different colours of the brand, the main ones before the others (`palette` in the API, read only). The form
  lets a person pick five in all.
- `type_pair` is an id of the playbook, checked by an enum in the API; a test compares the enum with the playbook. Empty means that the app chooses.
- A WhatsApp number is stored as E.164, which the database checks. A mobile number of Bangladesh may be typed without its country code; for any other country
  the code is required, because guessing it would send buyers to a stranger.
- The colours of a logo come from k-means with 5 groups on a 64 pixel copy, measured in OKLab, without randomness. The copy takes single pixels and mixes none,
  so a soft edge does not become a colour. The person sees the result in the form and saves it, or not.
- WhatsApp number, page name and delivery area are facts: AI text may repeat them (P5-02). The prompt does not contain them; the number never goes to an AI
  provider.
- `words_never` may hold rude words, because a brand may forbid exactly those. All other texts go through the filter.

## Alternatives
- A third list of colours for the palette: two places for one fact, and every brand of today would start without a palette.
- A table `brand_profiles`: one row for each brand, so only one more join.
- Finding the colours in the browser: no upload, but a second implementation of the colour maths.

## Consequences
- `fonts` stays in the API and the database, because approved cases (UT-SCH-002, UT-SCH-005) name it. Removing it needs the team and a migration.
- Vision, traits, style and word rules do not change an ad yet; P5-10 uses them.
- A backup holds the whole profile. A damaged part of it is left out when it is restored, and the rest stays.
