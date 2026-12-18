# Ad tools: image, editing and AI resources

Which tools AdBanao can use to remove backgrounds, compose and edit ads, and (optionally) generate images, with the licence of each checked, whether it is really free for a public product, and where it plugs in.

Checked on **2026-12-05**. Sources: four tool lists from a ChatGPT conversation (owner, 2026-12-05), re-checked against the project pages named in the "Source" column. Not legal advice. Re-check a licence before shipping a tool.

## The rule

AdBanao must let people make ads **for free**. A tool is acceptable only when all of these hold:

1. Free to use with **no credit card** and no paid API.
2. The licence allows **use in a public, deployed product** (not only personal or research use).
3. It runs in the **user's browser** or on our **free** hosting, so we do not pay per ad.

"Open source" is not the same as "free for us". Four traps showed up while checking (see [Corrections](#corrections-to-the-chatgpt-notes)): a **network-copyleft licence (AGPL)**, **non-commercial model licences**, **paid "extended" licences**, and **hosting that forbids commercial services**.

Legend: ✅ use · 🟡 only under the stated condition · ❌ do not use in production · ❔ could not verify.

## Short answer

| Job | Use this | Avoid / later |
| --- | --- | --- |
| Compose and edit the ad (the editor) | **Konva** (MIT), already chosen in [03-tech-stack.md](03-tech-stack.md). **Fabric.js** (MIT) is the fallback | OpenGPEX (GPL-3.0), Editx (alpha), OpenShop (pre-1.0, single HTML app) |
| Render the finished ad on the server | **Pillow** (already in the backend), plus scene JSON | |
| Remove a product background | **BiRefNet-lite** (MIT, 44M parameters), in the browser through Transformers.js / ONNX Runtime | RMBG 2.0 (non-commercial); IMG.LY (AGPL, see below) |
| Fonts | Google Fonts under the SIL Open Font License, bundled by us | |
| Icons in the app | **Lucide** (ISC), UI only | Baking Lucide icons into exported ad images |
| Backgrounds | Our own SVG shapes and CSS gradients; the user's own photos | SVG Backgrounds (extended licence needed) |
| Stock photos | Optional, through Unsplash or Pexels with their rules | Making them a requirement |
| Ad text AI | The free Gemini and Groq tiers already planned ([ADR 0007](adr/0007-ad-engine-ai-designer.md)) | Hosting our own model |
| Generated images | Not now. If ever: FLUX.1 schnell or Stable Diffusion on a separate paid-by-nobody setup | ComfyUI on free hosting, FLUX.1 dev |
| Same photo? / text in photo / colours | imagehash (BSD), Tesseract.js (Apache-2.0), Color Thief (MIT): see [section 8](#8-more-free-tools-the-notes-missed) | |
| Export | jsPDF (MIT) in the browser, WeasyPrint (BSD) on the server | |
| Hosting | Render + Neon (live now) | GitHub Pages (forbids commercial services) |

## Two modes, one rule

The same split the ChatGPT notes suggested, matching our [roadmap](07-roadmap.md):

1. **Standard Ad Maker** (the product, no AI image generation): templates, Konva editor, Pillow renderer, price and claim checks. Everything in the ✅ column. This is what ships first.
2. **AI Creative Studio** (optional, later): generated backgrounds and scenes. Needs real compute (a GPU), so it can only exist as a separate, switched-off-by-default service. Nothing in mode 1 may depend on it.

**Editable project file is core, not optional.** Every ad is saved as the final PNG/JPEG plus the **scene JSON** (photo reference, text layers, shapes, positions, template, edit history). This is already the design in [ADR 0007](adr/0007-ad-engine-ai-designer.md) and goals A1, A5 and A6, so editing after generation never depends on a flattened image.

## 1. Background removal

| Tool | What it does | Licence (verified) | Free for production? | How AdBanao could plug it in | Source |
| --- | --- | --- | --- | --- | --- |
| [BiRefNet](https://github.com/ZhengPeng7/BiRefNet) | AI segmentation, separates a product from its background | **MIT** (GitHub, active: last push 2026-11-30) | ✅ licence. Cost is compute | Server step or in the browser (see next row) | GitHub |
| [BiRefNet-lite](https://huggingface.co/ZhengPeng7/BiRefNet_lite) | Smaller BiRefNet, 44.4M parameters | **MIT** (model card) | ✅ licence. Smallest realistic option | Run in the user's browser (Transformers.js + ONNX Runtime Web) so the cost is the user's device, not our server. Needs a test on a phone | Hugging Face |
| [IMG.LY Background Removal](https://github.com/imgly/background-removal-js) | Browser background removal | **AGPL** ("free for use under the AGPL"; other licensing by contacting IMG.LY) | 🟡 AGPL requires publishing the source of the whole app that serves it to users. Possible only if AdBanao itself is open source under AGPL-compatible terms. Decide with the team before using. Also host the model files ourselves (it loads them from IMG.LY by default) | Not planned. BiRefNet-lite avoids the question | npm README |
| [BRIA RMBG 2.0](https://huggingface.co/briaai/RMBG-2.0) | Background removal model | **CC BY-NC 4.0**; commercial use needs a paid agreement with BRIA | ❌ non-commercial only | None | Bria README |

**Decision rule:** background removal is optional in the editor ("Remove background" button). If BiRefNet-lite is too slow in the browser, the feature is hidden, not paid for.
It is hidden by default: the button shows and the model can load only in a web build made with `VITE_FEATURE_CUTOUT=true`.

## 2. Ad composition and editing

| Tool | What it does | Licence (verified) | Free for production? | Plug-in point | Source |
| --- | --- | --- | --- | --- | --- |
| [Konva](https://konvajs.org/) (+ `react-konva`) | Canvas scene graph: drag, resize, rotate, layers, text, export | **MIT** (npm package page). GitHub's licence detector says "other" only because of the file layout. Very active: last push 2026-12-04, 15k stars | ✅ | **Chosen editor** (goal U6). Layers map one to one to scene JSON | licenses.dev, GitHub |
| [Fabric.js](https://fabricjs.com/) | Canvas objects, text, images, filters, SVG import/export | **MIT** (GitHub, v7.3.1). Very active: 31k stars, last push 2026-12-04 | ✅ | Fallback if Konva cannot do something (rich text, filters). Do not run both | GitHub |
| SVG | Vector shapes, patterns, gradients | Web standard | ✅ | Decorations, badges, template shapes | [MDN](https://developer.mozilla.org/en-US/docs/Web/SVG) |
| HTML Canvas API | Drawing and image export in the browser | Web standard | ✅ | Konva draws on it. Export of the preview | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Canvas_API) |
| [Pillow](https://pillow.readthedocs.io/) | Python resize, crop, composite, text | Permissive Pillow licence (not re-read today); already in `requirements.txt` (13.0.0) | ✅ | **Server renderer** (goal A3). Same scene JSON as the editor | docs |
| [Editx](https://editx-sdk.vercel.app/) | Ready-made editor: crop, adjust, filter, annotate, export | MIT per the project site. npm `@editx/image-editor` is **0.1.0-alpha.6** | 🟡 licence fine, but alpha. Try only as a sandbox for "adjust photo" tools. Two different GitHub projects use the name "editx"; check you have the right one | Photo adjustments (brightness, contrast) if we do not build them | search, npm |
| [OpenShop](https://sysadmindoc.github.io/projects/Openshop/) | Browser editor: layers, filters, PSD import/export | **MIT** for the project at `SysAdminDoc/Openshop`. Version 0.16.0, no tagged release. The repository named in the notes (`pesach/Openshop1`) was not found | 🟡 pre-1.0, a single HTML app built on Fabric.js. Not made to be embedded. Reference only | None | project page |
| [OpenGPEX](https://comfyui-wiki.com/en/news/2026-09-02-opengpex-comfyui-image-editor) | Browser editor with layers and masks; AI generation through your own ComfyUI | **GPL-3.0** | 🟡 copyleft: embedding it would make AdBanao's frontend GPL. Generation needs your own ComfyUI (a GPU). Skip | None | article |
| Patchy | "Photoshop-style" editor | ❔ The repository named in the notes (`shabanmohd/patchy`) was not found. A different project called Patchy is a desktop program | ❔ | None | search |
| GIMP, Photopea, Krita | Full desktop or hosted editors | ❔ not checked | They are separate programs, not parts we can ship. Do not depend on them | None | |

### What the editor must support (from the notes) and which goal covers it

| Feature | Tool | Goal |
| --- | --- | --- |
| Edit text (headline, font, size, colour, position) | Konva text + scene JSON | U6, A6 |
| Layers: select, hide, duplicate, reorder, delete | Konva + layer panel | U6 |
| Replace, resize, crop, rotate, move the product image | Konva transformer | U6, A7 |
| Undo and redo without losing the original | Scene versions (every edit is a version) | A5, A6 |
| Brightness, contrast, saturation, blur | Konva filters (or Fabric.js) | later |
| Erase, draw, retouch pixels | Not planned for v1 (needs a pixel editor) | later |
| Remove object, fill background | LaMa (Apache-2.0) needs a server and a GPU | later, optional |
| AI region editing, background replacement | Diffusers inpainting. Needs a GPU | AI Creative Studio only |

Every edit changes the ad, so **every edit clears approval and re-runs verification** (rule from the product definition). This applies to all of the above.

## 3. Backgrounds, gradients, fonts, icons

| Tool | Licence | Free for production? | How we use it | Source |
| --- | --- | --- | --- | --- |
| [CSS Gradient](https://www.cssgradient.io/) | A generator; gradients are plain CSS/SVG values | ✅ (we write our own gradient values) | Background presets in templates. Terms of the site not read | |
| [Google Fonts](https://fonts.google.com/) | Each font has its own licence. The ones we use (Inter, Source Serif 4, Hind Siliguri, Noto Serif Bengali) are under the SIL Open Font License, which allows bundling and use in images and ads | ✅ for the fonts we use | Bundle the font files with the backend (goal A2) so exported ads match the editor and Bangla shapes correctly. **Not re-verified today:** Google's FAQ pages could not be read; read each font's `OFL.txt` before bundling | |
| [Lucide](https://lucide.dev/) | **ISC**, plus MIT for icons derived from Feather. Keep the licence notice in what you ship | ✅ in the app interface (list the licence on a licences page) | 🟡 Do not bake Lucide icons into exported ad images: nobody has published a rule for rendered artwork, and ads are copies that leave our site. Use our own SVG shapes for badges | [licence](https://lucide.dev/license.md) |
| [SVG Backgrounds](https://www.svgbackgrounds.com/) | Free licence covers placing a graphic in your own design. **Templates and customizable products that many users use need the extended licence** (paid). The files may never be distributed individually | ❌ for AdBanao, which is a template product | Draw our own patterns instead | extended licence page |

## 4. Stock photos (optional backgrounds)

| Platform | What the licence says (checked) | Verdict |
| --- | --- | --- |
| [Unsplash](https://unsplash.com/) | Free for commercial use, no attribution required. **Not allowed: compiling the images to replicate a similar or competing service.** | 🟡 Optional picker through their API only. Read the API guidelines first (attribution, hot-linking, rate limits: not checked) |
| [Pexels](https://www.pexels.com/) | Free if you follow rules. Not allowed: selling unaltered photos, redistributing through other stock sites, implying a person or brand endorses the product, showing identifiable people in a bad light | 🟡 Same: optional, API terms not checked |

Stock images must never be required to make an ad. The user's own product photo is always the main image. A stock photo someone picks becomes part of an ad that **names a price and a product**: the "implied endorsement" rule above matters.

## 5. AI and machine learning

| Tool | What it does | Licence (verified) | Free for production? | Use in AdBanao | Source |
| --- | --- | --- | --- | --- | --- |
| [Transformers.js](https://github.com/huggingface/transformers.js) | Runs models in the browser | **Apache-2.0** (GitHub, active) | ✅ | Runs BiRefNet-lite in the browser | GitHub |
| [ONNX Runtime](https://onnxruntime.ai/) | Runs ONNX models (Web version uses WebAssembly or WebGPU) | MIT (not re-verified: the repository lookup failed) | ✅ expected | Under Transformers.js | |
| [Hugging Face](https://huggingface.co/) | Model hub | The site is free; **each model has its own licence** | 🟡 per model | Where we download weights. Record the licence of every model we use in this doc | |
| [Ollama](https://ollama.com/) | Runs open models locally | **MIT** (GitHub, active) | ✅ licence. Needs a machine to run on | Local development of the text AI only. It cannot run on Render's free service | GitHub |

For the text AI (headline, description, call to action, colour and layout suggestions) the plan stays: free Gemini and Groq tiers behind one interface ([ADR 0007](adr/0007-ad-engine-ai-designer.md)). Free tiers have rate limits and terms that change: the AI must stay optional and the page must work without it.

## 6. Generative image models (AI Creative Studio, optional and later)

You need these only for lifestyle scenes, artistic backgrounds, lighting and 3D-style compositions. **A free public product cannot pay for this compute**, so it stays off until there is a way to fund it.

| Tool | Licence (verified) | Verdict |
| --- | --- | --- |
| [Diffusers](https://github.com/huggingface/diffusers) (text-to-image, image-to-image, inpainting, outpainting, ControlNet) | **Apache-2.0** (library). The licence of each model it loads is separate | 🟡 library is fine; check the model |
| [FLUX.1 schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | **Apache-2.0**, "personal, scientific and commercial" | 🟡 licence fine; large, needs a GPU |
| FLUX.1 dev | **Non-commercial** licence (Black Forest Labs, listed in search results; not on the page fetched) | ❌ |
| Newer FLUX versions (for example FLUX 3 Klein) | Not checked | ❔ |
| [Stable Diffusion](https://huggingface.co/CompVis/stable-diffusion) | **CreativeML Open RAIL-M**: commercial use allowed, but its use restrictions must be passed on, and the generated images follow them | 🟡 |
| [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | **GPL-3.0** (GitHub, very active) | 🟡 as a separate server it is fine; do not embed. Needs a GPU |
| [SAM 2](https://github.com/facebookresearch/sam2) | **Apache-2.0** (GitHub; last push 2026-05-30) | 🟡 object selection; heavy without a GPU |
| [LaMa](https://github.com/advimman/lama) | **Apache-2.0** code (last push 2025-02; check the weights file) | 🟡 object removal; server only |
| [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) | **BSD-3-Clause** code (last push 2024-08; check the weights) | 🟡 upscaling; server only |
| [OpenCV](https://opencv.org/) | Not re-checked today | ❔ only if Pillow is not enough |

**Hardware note (from the owner's chat):** a Ryzen 5 laptop with 16 GB and no NVIDIA GPU cannot generate images with large models in a useful time, and Render's free web service has far less. Generation is a later, separate project, not part of the 50% for 17 December.

## 7. Hosting for the front end

| Platform | Facts (checked) | Verdict |
| --- | --- | --- |
| [Cloudflare Pages](https://pages.cloudflare.com/) | Free plan: 500 builds a month, 20,000 files, 25 MiB per file, 100 projects, no bandwidth limit listed | ✅ possible later for the React app. Not needed now: Render serves it at the same address as the API. Cloudflare R2 asked us for a card, so check before adding any other Cloudflare product |
| [GitHub Pages](https://pages.github.com/) | 1 GB site, 100 GB a month (soft). **Not allowed as free hosting for online businesses or commercial software as a service** | ❌ for the app. Fine for documentation only |

## 8. More free tools the notes missed

Added 2026-12-05. Licence, activity and stars come from each project's GitHub record read on that date; "not detected" means GitHub could not read the licence file, so open the file before relying on it.

| Need | Tool | Licence | Free for production? | Where it plugs in |
| --- | --- | --- | --- | --- |
| Background removal on the server (simplest) | [rembg](https://github.com/danielgatis/rembg) | **MIT**, very active, 26k stars | ✅ code. It downloads model files (U2-Net and others) with their own licences: record each one here before use. Needs memory and CPU, so not on Render's free instance | Alternative to BiRefNet-lite when the browser route is too slow |
| In-browser segmentation of the product | [MediaPipe](https://github.com/google-ai-edge/mediapipe) (Image Segmenter) | **Apache-2.0**, very active | ✅ code; check the licence of each model file | Cheaper cut-out of simple products on phones |
| Bangla text shaping | [HarfBuzz](https://github.com/harfbuzz/harfbuzz) (used by Raqm and Pillow) | Not detected (HarfBuzz publishes a short MIT-style licence; confirm in the file) | ✅ | Goal A2: Bangla conjunct letters must render correctly in the exported PNG |
| Font inspection and subsetting | [fontTools](https://github.com/fonttools/fonttools) | **MIT** | ✅ | Check that a font really has the Bangla glyphs; shrink bundled fonts |
| Server image resizing and formats (Node) | [sharp](https://github.com/lovell/sharp) | **Apache-2.0** | ✅ | Only if a Node service is ever added. The Python backend already has Pillow |
| Pillow (renderer) | [Pillow](https://github.com/python-pillow/Pillow) | Not detected by GitHub (long-standing permissive HPND-style licence; read `LICENSE`) | ✅ | Goal A3 |
| Same photo? (replaced-photo check) | [imagehash](https://github.com/JohannesBuchner/imagehash) | **BSD-2-Clause** | ✅ | Goal A7 and the verification goals: compare the photo in the ad with the product photo (perceptual hash) |
| Read text printed in a photo | [Tesseract.js](https://github.com/naptha/tesseract.js) (browser) or Tesseract (server) | **Apache-2.0** | ✅ | Verification: spot a price or claim printed on the product photo that disagrees with the ad. Slow and imperfect: use as a warning, never as proof |
| Colour palette from the product photo | [Color Thief](https://github.com/lokesh/color-thief) | **MIT** | ✅ | Suggest background and text colours from the product (the "colour recommendation" idea in the notes) |
| Colour picker in the editor | [react-colorful](https://github.com/omgovich/react-colorful) | **MIT**, 3 KB | ✅ | Goal U6 toolbar |
| Undo and redo of edits | [Immer](https://github.com/immerjs/immer) | **MIT** | ✅ | Goal A6/U6: each edit is a new scene version; Immer keeps old versions cheap |
| Icons (interface and ad badges) | [Phosphor](https://github.com/phosphor-icons/core), [Tabler](https://github.com/tabler/tabler-icons), [Heroicons](https://github.com/tailwindlabs/heroicons) | All **MIT** | ✅ keep the licence file; same "notice in copies" care as Lucide | Choose one pack for the app. For icons baked into exported ads, prefer our own SVG shapes |
| PDF export of an ad (browser) | [jsPDF](https://github.com/parallax/jsPDF) | **MIT** | ✅ | Goal U8: "download the report" and print-ready ad |
| PDF export (server) | [WeasyPrint](https://github.com/Kozea/WeasyPrint) | **BSD-3-Clause** | ✅ | Verification report as PDF from HTML and CSS |
| Image from an HTML block (browser) | [html-to-image](https://github.com/bubkoo/html-to-image) | **MIT** | ✅ | Only for quick previews; the real export stays the Pillow renderer so the PNG matches the scene |
| HTML and CSS to SVG | [Satori](https://github.com/vercel/satori) | **MPL-2.0** (file-level copyleft: changes to Satori's own files must be shared) | 🟡 fine unmodified | Alternative renderer idea; not needed while Pillow works |
| SVG to PNG | [resvg-js](https://github.com/thx/resvg-js) | **MPL-2.0**, last push 2026-06 | 🟡 fine unmodified | Only if we render SVG on a Node service |
| QR code on an ad (shop link) | [python-qrcode](https://github.com/lincolnloop/python-qrcode) | Not detected (it is a permissive BSD-style licence; read `LICENSE`) | ✅ expected | Optional layer: shop or WhatsApp link |

### Free sources that are not tools (check each licence)

| Source | What it is | Note |
| --- | --- | --- |
| Pixabay, Openverse, Wikimedia Commons | Stock photos and openly licensed images | Not checked in this pass. Pixabay has its own licence; Openverse and Wikimedia mix licences per image, some of which require credit. Use only when the licence is shown on the image, and keep the credit |
| unDraw, Open Peeps, Hero Patterns | Illustrations and patterns | Not checked. Their licences differ (some need credit). Our own SVG shapes avoid the question |
| Bangla fonts on Google Fonts (Hind Siliguri, Noto Sans and Serif Bengali, Anek Bangla, Baloo Da 2, Tiro Bangla) | More Bangla type for templates | Believed OFL; the Google pages could not be read today, so read each font's `OFL.txt` before bundling |
| Gemini and Groq free tiers | Text AI | Already planned. Free tiers change; keep AI optional |
| LanguageTool, nspell | Spelling and grammar checks of the ad text | Not checked: LanguageTool is LGPL and heavy to host; nspell is small. Only if the verification goals need it |

## Corrections to the ChatGPT notes

1. **IMG.LY is AGPL**, not a plain free library. The notes listed it without a licence.
2. **RMBG 2.0 is non-commercial** (CC BY-NC 4.0). The note said "subject to non-commercial licence" but still recommended looking at it. It is out.
3. **FLUX.1 dev is non-commercial.** Only FLUX.1 schnell (Apache-2.0) is usable commercially, and it needs a GPU.
4. **OpenGPEX is GPL-3.0** and its generation needs your own ComfyUI.
5. **Konva looks unlicensed on GitHub** (shown as "other") but is MIT on npm. Use the npm licence.
6. **Editx is an alpha** (0.1.0-alpha.6). Good to test, not to depend on.
7. **Two tools were not found as named:** `pesach/Openshop1` and `shabanmohd/patchy`. A real MIT editor called Openshop exists under another owner; Patchy was not found.
8. **SVG Backgrounds needs a paid extended licence** for a template product like ours.
9. **GitHub Pages forbids commercial services** and is not a host for AdBanao.
10. **Lucide** needs its licence notice kept; do not bake its icons into exported ads.
11. The links in the original notes carried `?utm_source=chatgpt.com`; the links here are clean.

## Where each tool plugs in (roadmap)

| Goal | Uses |
| --- | --- |
| A1 Scene JSON schema | Editable project file (all editing tools read and write it) |
| A2 Fonts and text fitting | Google Fonts under OFL, bundled; Pillow with Raqm for Bangla |
| A3, A4 Renderer and templates | Pillow, own SVG shapes and CSS gradients |
| A5, A6 Versions, editing API | Scene JSON + versions; undo and redo |
| A7 Replace photo | Optional BiRefNet-lite background removal |
| U6 Editor screen | Konva (`react-konva`), Lucide for the toolbar icons |
| AI text (F8, A-series) | Gemini and Groq free tiers |
| AI Creative Studio | Nothing now. Needs a funded GPU service |

## How to add a tool later

1. Read the licence file of the exact package or model, not a summary.
2. Check the three rules at the top. No card, public use allowed, no cost per ad.
3. Add a row here with the licence, the date and the link you read.
4. Put the tool behind an interface (for example `BackgroundRemover`) so it can be switched off or replaced without touching the rest.
5. Add its licence to the licences page of the app when the licence asks for a notice.

## Not verified in this check

- ONNX Runtime and OpenCV licences (known to be permissive; the repository lookup failed or was not run). Pillow, HarfBuzz and python-qrcode: GitHub could not detect the licence file.
- Google Fonts licence pages (the fetched pages did not state the terms); the OFL status of the four fonts we use is from our own earlier knowledge.
- Terms of the Unsplash and Pexels APIs, of CSS Gradient, and whether Cloudflare Pages needs a card.
- Weights files of LaMa and Real-ESRGAN, and community ONNX copies of BiRefNet-lite.
- Whether BiRefNet-lite runs fast enough in a phone browser. This needs a real test.

Sources checked: [IMG.LY README](https://cdn.jsdelivr.net/npm/@imgly/background-removal@1.7.0/README.md), [BiRefNet_lite model card](https://huggingface.co/ZhengPeng7/BiRefNet_lite), [RMBG-2.0 README](https://raw.githubusercontent.com/Bria-AI/RMBG-2.0/dev/README.md), [FLUX.1 schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell/blob/main/README.md?code=true), [CreativeML Open RAIL-M guide](https://sktelecom.github.io/en/guide/use/obligation/creativeml/), [Unsplash licence](https://unsplash.com/license), [Pexels rules](https://help.pexels.com/hc/en-us/articles/360042332714-What-are-the-rules-for-using-Pexels-photos-or-videos), [Lucide licence](https://lucide.dev/license.md), [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits), [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits), [Konva on licenses.dev](https://licenses.dev/npm/konva/9.3.22), [Fabric.js package](https://cdn.jsdelivr.net/npm/fabric@7.3.1/package.json), [OpenGPEX article](https://comfyui-wiki.com/en/news/2026-09-02-opengpex-comfyui-image-editor), [Openshop page](https://sysadmindoc.github.io/projects/Openshop/), and the GitHub repository records (licence, stars, last push) read on 2026-12-05.
