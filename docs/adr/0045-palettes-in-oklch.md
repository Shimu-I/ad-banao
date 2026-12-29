# ADR 0045: Palettes are derived in OKLCH and checked with WCAG

Status: proposed (2026-12-29, agent, task P5-05). Becomes accepted when the owner merges the pull request.

## Context
An ad gets its colours from 1 to 5 swatches of a brand, or of a look in the playbook, and from an occasion such as Eid. Sellers choose colours that cannot be
read together, and nobody corrects them by hand.

## Decision
- `app/domain/palette.py` derives five roles: background, surface, text, accent and on-accent. It is pure code without a new package.
- The first swatch is the background, the strongest of the others the accent. One strong colour alone is the accent on a light tint of itself.
- Text on the background and the surface, and words on the accent, have a contrast of 4.5; the accent on the background and the surface has 3. The limits come
  from the playbook. A colour that misses its limit gets the smallest change of lightness that reaches it; its hue stays.
- With an occasion, its swatches give the background and the text. The accent mixes lightness and chroma of both by the playbook's share, but its hue
  stays within 15 degrees of the occasion's: halfway between a blue brand and the gold of Eid lies a green that is neither.

## Alternatives
- HSL: its lightness does not follow the eye, so a yellow and a blue of the same lightness differ much in contrast.
- Refusing colours that cannot be read together: the seller would have to solve it.

## Consequences
- Black or white reaches 4.58 on every colour, so the rules may not ask for more; the engine refuses them.
- Red on the green of Victory Day has to become light, almost pink, to reach 3. A person decides whether version 2 of the playbook uses other colours (P8-15).
- No ad uses the engine yet: P5-10 and P5-11 do.
