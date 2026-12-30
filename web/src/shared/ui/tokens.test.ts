import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { describe, expect, it } from "vitest";

import { TEXT_SIZES } from "@/shared/lib/utils";

const require = createRequire(import.meta.url);
const web = dirname(require.resolve("../../../package.json"));
const css = readFileSync(join(web, "src/shared/ui/tokens.css"), "utf-8");

/** The --ui-* values in the block that starts with `selector`. */
function theme(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`);
  const block = css.slice(start, css.indexOf("}", start));
  return Object.fromEntries([...block.matchAll(/--ui-([\w-]+): ([^;]+);/g)].map(([, name, value]) => [name, value]));
}

const THEMES = { light: theme(":root"), dark: theme(':root[data-theme="dark"]') };

/** Relative luminance of a #rrggbb colour (WCAG 2.2). */
function luminance(colour: string): number {
  const [red, green, blue] = [1, 3, 5].map((at) => {
    const part = parseInt(colour.slice(at, at + 2), 16) / 255;
    return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
}

function contrast(one: string, other: string): number {
  const [dark, light] = [luminance(one), luminance(other)].sort((a, b) => a - b);
  return (light + 0.05) / (dark + 0.05);
}

const PAGE = ["canvas", "surface", "sunken", "field"];
const TEXT_PAIRS = [
  ...["fg", "fg-soft", "outline"].flatMap((text) => PAGE.map((ground) => [text, ground])),
  ...["canvas", "surface"].map((ground) => ["error-fg", ground]), // the error under a form field
  ["on-brand", "brand"],
  ["on-brand", "brand-strong"],
  ["on-danger", "danger"],
  ["on-danger", "danger-strong"],
  ["success-fg", "success-bg"],
  ["warning-fg", "warning-bg"],
  ["error-fg", "error-bg"],
];
const EDGE_PAIRS = ["control", "focus"].flatMap((edge) =>
  ["canvas", "surface", "field"].map((ground) => [edge, ground]),
);

describe("design tokens", () => {
  it("[UT-WEB-011] gives every colour a value in both themes", () => {
    expect(Object.keys(THEMES.light).length).toBeGreaterThan(20);
    expect(Object.keys(THEMES.dark)).toEqual(Object.keys(THEMES.light));
  });

  describe.each(Object.entries(THEMES))("in the %s theme", (_name, colours) => {
    it.each(TEXT_PAIRS)("[UT-WEB-011] %s can be read on %s (4.5 to 1)", (text, ground) => {
      expect(contrast(colours[text], colours[ground])).toBeGreaterThanOrEqual(4.5);
    });

    it.each(EDGE_PAIRS)("[UT-WEB-011] the %s line can be seen on %s (3 to 1)", (edge, ground) => {
      expect(contrast(colours[edge], colours[ground])).toBeGreaterThanOrEqual(3);
    });
  });

  it("[UT-WEB-011] names the type sizes that cn() knows", () => {
    expect([...css.matchAll(/--text-(\w+): /g)].map(([, name]) => name)).toEqual(TEXT_SIZES);
  });

  it("[UT-WEB-011] takes the fonts from this site, with Bangla letters and the taka sign", () => {
    const fonts = [...css.matchAll(/@import "(@fontsource-variable\/[\w-]+)"/g)].map(([, name]) =>
      readFileSync(join(web, "node_modules", name, "index.css"), "utf-8"),
    );
    expect(fonts).toHaveLength(2);
    for (const [index, family] of ["DM Sans Variable", "Noto Sans Bengali Variable"].entries()) {
      expect(css).toContain(`"${family}"`);
      expect(fonts[index]).toContain(`font-family: '${family}'`);
      expect(fonts[index]).not.toContain("http");
    }
    expect(fonts[1]).toContain("U+9E6-9FE"); // Bangla digits and U+09F3, the taka sign
  });
});
