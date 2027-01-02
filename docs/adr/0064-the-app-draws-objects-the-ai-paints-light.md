# ADR 0064: The app draws the objects of a background, the AI paints only light and texture

Status: proposed (2027-01-02, agent, task P6-11). Becomes accepted when the owner merges the pull request.

## Context
Image models draw objects badly (bent lanterns, broken pencils), and the prompts of P5 asked for such objects. The only look at a painting was for writing (ADR 0052, 0053).

## Decision
- **Eight shapes drawn by code** in `app/rendering/shapes.py`: lanterns, moon, garlands, leaves, flowers, confetti, candles, pencils. They are plain geometry in the ad's colours, with no icon set and no
  package. Each is drawn on a small tile at four times the final size, so that its edges are smooth.
- **Who gets which** is in `SHAPES` in `app/ai/planner/library.py`, next to the words for the painter. An occasion decides before the look; "clean minimal", "bold pop" and "dark luxury" have none, and
  neither has an ad in a brand's own colours without an occasion. The playbook is unchanged.
- **The scene stores names and a seed** (`design.shapes`), and the compositor draws them over whatever background there is. An ad from before has no such entry and is drawn as it was.
- **Places are found when the ad is drawn.** Shapes keep out of every slot in use, of the words as they are placed, of added texts and of a festival frame's corners, also after the seller moved something.
  They get smaller until they fit; one that fits nowhere is left out.
- **The painter** is asked for light, texture, colour and blur. A planner's prompt with a word from a list of things, beings and places is replaced by the usual one for the look or occasion.
- **The look at a painting** asks for writing, objects (also malformed ones), people and flags in one call. Any of them, and the next source is used. An answer that leaves one out is no answer.
- **The create page** no longer puts the name of the product into the prompt of a mood.
- **Library:** `look_version` says what an AI was asked about a picture (migration 0069). Ads get only pictures of the current version; the nightly job asks about the older ones before it paints, and takes out
  those with objects. Ads that already show one keep it.

## Alternatives
- Shapes in the playbook: a new version of 1,000 lines for eight words, and the same mapping in two files while old plans exist.
- Draw them into the background picture: they would lie under the product or the words when the seller moves something.
- Store the places: they would be wrong after each change of the layout.
- Delete the library: cannot be taken back, and some of its pictures are good.

## Consequences
- An ad that is full has small shapes or none, above all in the wide sizes.
- The word list cannot be complete; the look at the painting is the second net.
- Library pictures from before are not used until a night has looked at them.
- The seller cannot switch the shapes off yet.
