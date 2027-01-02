# ADR 0055: The browser finds the outline of the product, the server cuts it out of the stored photo

Status: proposed (2027-01-01, agent, task P5-16). Becomes accepted when the owner merges the pull request.

## Context
A product without its background looks better on a coloured ad, and the arrangements of ADR 0050 are made for it. The old button (BiRefNet, a 220 MB download) never worked on the live site and was
hidden (P0-05), and its result never reached the server. Invariant 1 says that AI never alters the product photo. The server is small and free, so it cannot run a model.

## Decision
- **The model runs in the browser:** u2netp (Apache-2.0, 4.6 MB) with ONNX Runtime Web (MIT). Both are files of this site and are loaded when somebody presses "Remove background" for the first time.
  No photo is sent to another company. The user agreed to the two packages, which are over 1 MB, on 2027-01-01.
- **The server uses only the outline.** `POST /products/{id}/cutout` takes the browser's picture, reads how clear each point is, throws its colours away and cuts the product out of the stored original
  (`make_cutout`). So every visible point comes from the seller's photo, whatever a browser sends. Refused: an outline of another shape, one without a product, one that removes nothing, and one for a
  photo that was replaced meanwhile (`photo_sha256`).
- **The original stays.** The cutout is a file of the kind `cutout`, linked in `product_images.cutout_file_id` to the photo it was made from. A new photo drops it.
- **An ad chooses.** The scene keeps the photo and may name the cutout next to it; `cutout: true` or `false` on an ad switches it, which is an edit like any other: a new version and a new approval.
  The person sees the result first and presses Keep. Suggested ads use a cutout that the seller kept.
- **The check** `integrity` compares both pictures with the product's. A backup carries the cutout; one that is not a cut of its photo is left out at the restore.
- **WebAssembly first, WebGPU when it helps:** WebGPU needs a runtime twice as big, so it is used only with a real graphics card and 4 GB of memory. When it fails, WebAssembly does the work. One
  thread only: more need headers that would block the pictures from the bucket.
- **CSP:** `'wasm-unsafe-eval'` is added to `script-src` only when the web build has WebAssembly in it. It allows WebAssembly, not JavaScript from text.
- **Ready compressed files:** the build puts a `.gz` next to the runtime and the model, and the server sends that.
- **On unless switched off:** a web build sets `VITE_FEATURE_CUTOUT` to `true`; any other value hides the button and loads nothing.

## Alternatives
- Store the browser's picture as it is: simple, but then anybody could store another product as "the photo without its background".
- rembg on the server: the free server has 512 MB for everything.
- BiRefNet-lite: better edges, but 40 times the download; it ran out of memory on phones and laptops.
- A better photo for the seller by a paid service: against invariant 7.

## Consequences
- First use downloads about 8 MB (12 MB with WebGPU); later uses nothing. The browser's page took at most about 370 MB of memory and 2 seconds in Chrome on the development computer, also for a photo of
  4000 x 2580. A phone with 2 GB is tried in P8-13; if it fails there, the flag can hide the button.
- The mask has 320 x 320 points. Thin things (straps, cables) and pictures where the product fills the frame can come out badly; that is why the person looks first.
- The web build is about 58 MB bigger, because both runtimes and their compressed copies are in it.
- Without WebAssembly there is no button, and every ad works with the original photo (invariant 5).
