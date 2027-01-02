# ADR 0062: The product in the finished picture is compared with the seller's photo

Status: proposed (2027-01-01, agent, task P6-08). Becomes accepted when the owner merges the pull request.

## Context
`photo_unchanged` compares names: the ad points to the product's photo, and the file is there. Nobody looked at the finished picture itself. A fault of the renderer, a damaged file or a
cutout of another product would have gone out with "your original photo, unchanged" (invariant 1).

## Decision
- **Rule `product_pixels`** (module `integrity`, tier 1, critical, blocking). It opens the saved PNG of the version.
- **The renderer says where, not what:** it notes which part of the photo it showed in which place. `app/rendering/product_pixels.py` makes that part again straight from the stored photo, by other steps than
  the renderer's, and compares.
- **Squares of 8 pixels, mean colour, at most 24 of 255 apart.** A fingerprint of the bytes cannot work, because every ad scales the photo. For a very small or thin product the squares are 4 or 2 pixels.
- **A cutout gives only its outline;** the colours are compared with the original photo.
- **Words, buttons, the logo and the soft patches behind words** may lie on the product: squares under them are left out. When less than a tenth is free the result is `cannot_verify`.
- **A picture from an older `RENDERER_VERSION`** may have the product elsewhere. When it differs the result is `cannot_verify` ("save it again"), not "changed".

## Measured
768 drawings (8 photos, among them fine stripes and noise; 4 sizes; the plain and every playbook arrangement; photo and cutout; moved and zoomed): no square was off by more than 18. A new spot of 24 pixels, a mirrored, a
25% darker or a pale product are found.

## Alternatives
- Draw the ad again and compare the two pictures: a fault of the renderer would be in both.
- A hash of the product's region, as the plan names it: it changes with each scaling, and with each word on it.

## Consequences
- Each check reads the finished picture from storage once more, and takes about 0.2 seconds longer.
- A change that is smaller than a square or paler than the limit is not seen.
- An ad whose words hide nearly the whole product cannot be approved any more; before it only got advice.
- Fix draws the ad again (since 2027-01-02, ADR 0059). For a picture of an older renderer (`cannot_verify`) the seller saves the ad again.
