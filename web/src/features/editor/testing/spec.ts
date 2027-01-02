import type { RenderSpec } from "../api";

const slots = {
  photo: { x: 0, y: 0, w: 44, h: 100 },
  logo: { x: 50, y: 8, fs: 2 },
  headline: { x: 50, y: 22, w: 46, fs: 4 },
  tagline: { x: 50, y: 55, w: 46, fs: 2 },
  price: { x: 50, y: 70, fs: 3 },
  button: { x: 74, y: 74, fs: 2 },
};

/** A render spec for tests, with places and colours of its own: the real ones are the server's (`render_spec.py`). */
export const testSpec: RenderSpec = {
  version: "test",
  renderer_version: 1,
  sizes: [
    { key: "fb", label: "Facebook post", width: 1200, height: 600 },
    { key: "ig", label: "Instagram square", width: 1000, height: 1000 },
  ],
  archetypes: [{ key: "classic", label: "Classic", layouts: { fb: slots, ig: slots } }],
  arrangements: [],
  templates: ["forest", "cream", "sunrise", "midnight", "sage"].map((key) => ({
    key,
    label: key,
    background: "#102030",
    text: "#f0f0f0",
    accent: "#80c0a0",
  })),
  backgrounds: [{ key: "teal-wash", label: "Teal wash", image_url: "/api/v1/render/background?key=teal-wash" }],
  fonts: [{ family: "DM Sans", languages: ["en"] }],
  limits: {
    max_position: 95,
    min_text_width: 10,
    min_photo_size: 5,
    min_font_size: 1,
    max_font_size: 12,
    max_zoom: 4,
    max_extras: 6,
    max_extra_text: 200,
    preview_max_side: 600,
  },
};
