import { describe, expect, it } from "vitest";

import { pictureName } from "./saveFile";

describe("the name of a saved picture", () => {
  it.each([
    ["Mustard oil (500 g)", "mustard-oil-500-g-fb.png"],
    ["সরিষার তেল", "সরিষার-তেল-fb.png"],
    ["../../etc", "etc-fb.png"],
    ["<!>", "ad-fb.png"],
  ])("%s becomes %s", (product, name) => {
    expect(pictureName(product, "fb")).toBe(name);
  });
});
