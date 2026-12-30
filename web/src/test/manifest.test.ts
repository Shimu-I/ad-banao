/** The web app manifest and its icons (P4-11): the files it names exist, in the sizes it says. */
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { describe, expect, it } from "vitest";

const web = dirname(createRequire(import.meta.url).resolve("../../package.json"));
const open = (file: string) => readFileSync(join(web, file));

interface Manifest {
  start_url: string;
  scope: string;
  icons: { src: string; sizes: string; type: string; purpose?: string }[];
}
const manifest = JSON.parse(open("public/manifest.webmanifest").toString()) as Manifest;

/** Width and height as the header of a PNG has them. */
const sizeOf = (png: Buffer) => `${String(png.readUInt32BE(16))}x${String(png.readUInt32BE(20))}`;

describe("the web app manifest", () => {
  it("[UT-WEB-038] has icons that exist in the sizes it names, with one that a phone may cut to its own shape", () => {
    const pictures = manifest.icons.filter(({ type }) => type === "image/png");
    expect(pictures.map(({ src }) => sizeOf(open(`public/${src}`)))).toEqual(pictures.map(({ sizes }) => sizes));
    expect(pictures.map(({ sizes }) => sizes)).toEqual(expect.arrayContaining(["192x192", "512x512"]));
    expect(manifest.icons.some(({ purpose }) => purpose === "maskable")).toBe(true);
  });

  it("[UT-WEB-038] does not name the folder the app is served from, and the page links to it", () => {
    expect([manifest.scope, manifest.start_url]).toEqual(["./", "./dashboard"]);
    const page = open("index.html").toString();
    for (const [, file] of page.matchAll(/<link rel="[^"]+" href="([^"]+)"/g))
      expect(open(`public${file}`).length).toBeGreaterThan(0);
    expect(page).toContain('rel="manifest"');
  });
});
