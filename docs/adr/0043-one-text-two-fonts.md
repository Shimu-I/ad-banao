# ADR 0043: One line of text, two fonts

Status: proposed (2026-12-29, agent, task P5-03). Becomes accepted when the owner merges the pull request.

## Context
The renderer had only DM Sans, which has no Bangla letters and no taka sign: Bangla came out as empty boxes and prices as "Tk". Ads mix
both scripts in one line ("Cold pressed সরিষার তেল, ৳285").

## Decision
- `app/rendering/fonts.py` lists the fonts by an id that is never renamed: `dm-sans`, `noto-sans-bengali`, `hind-siliguri`. All are bundled, with
  their SIL Open Font License files.
- A text is split by script. Bangla letters, digits, the taka sign and the danda use the Bangla font, everything else DM Sans, and all parts stand on
  one baseline. `TextFont` measures and draws like one font, so wrapping and shrinking did not change.
- Noto Sans Bengali is the font for Bangla, because the web app shows it too. Hind Siliguri is there for the font pairs of the playbook (P5-04).
- A text that is too long is shortened by whole Bangla letters, with their vowel signs and joined letters.
- Without Raqm the app still starts, but in production `/health/ready` answers 503 and the log has an error. The image installs FriBidi, which Pillow's own
  Raqm needs from the system.

## Alternatives
- Noto Sans Bengali for a whole line that has any Bangla: its Latin letters differ from the rest of the ad.
- Refusing to start without Raqm: English ads, sign-in and downloads would be gone too, for a fault only Bangla ads have.

## Consequences
- `RENDERER_VERSION` is 2. An ad approved earlier keeps its approval; its picture is drawn with the taka sign from now on.
- Tests compare the pictures with goldens and read the words back with Tesseract, which CI installs. It misreads some conjuncts of Hind Siliguri that are
  drawn correctly, so that font has goldens only.
- The fonts add 1.3 MB to the image.
