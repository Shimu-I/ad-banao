# ADR 0051: One way to write a price, and rules for the post text

Status: proposed (2026-12-31, agent, task P5-12). Becomes accepted when the owner merges the pull request.

## Context
The picture of an ad said ৳1,000 and the text to post with it ৳1000 (REG-004). In Bangla there were three forms: ৳1,000 on the picture, ৳১০০০ in the editor and ১,০০০৳ in
the post. The post text had no length limit, used general hashtags such as #ShopNow, and promised delivery "all over Bangladesh" when the seller had written nothing.

## Decision
- `format_price(amount, currency, locale)` in `app/domain/money.py` writes the price on the ad. `formatPrice` in `web/src/shared/lib/money.ts` follows the same rules for the
  editor, the lists and the post text, and the tests of both hold the same table. The sign comes first, thousands have commas, and Bangla ads have Bangla digits: ৳1,000 and ৳১,০০০.
- The price check accepts English digits on a Bangla ad too, because older ads have them. `RULESET_VERSION` is 3.
- AI prompts and the basic texts keep English digits (`money` in `app/domain/generation.py`).
- Five places to post, each with its own template and limit in characters: Facebook 3,000 (what the API stores; Facebook takes far more), Instagram 2,200, WhatsApp status 700,
  Reels 2,200. Instagram is a new value of `ad_post_texts.platform` (0058).
- A text that is too long loses, in this order: the end of the description, the ends of the features, both of them, the ends of the seller's notes. The name, the price and the unit
  are never cut.
- Hashtags come from the product's name, the brand and, on Instagram and Reels, features of up to three words; five at most. A status has none.
- Without a delivery text there is no delivery line.

## Alternatives
- The browser's own format for Bangla (`bn-BD`): it puts the sign last and groups by lakh, unlike the picture.
- Writing the post text on the server: one formatter instead of two, but the editor would need a request for every letter typed.
- Raising the API's limit for Facebook: nobody writes 63,000 characters for one product.

## Consequences
- A saved Bangla ad keeps its old digits until it is made again. Its post text already has Bangla digits.
- Going back before 0058 removes the Instagram texts from the table; the scene of each version keeps them.
- The limits of the platforms can change. They are in one list, `PLATFORMS` in `web/src/features/ads/postText.ts`.
