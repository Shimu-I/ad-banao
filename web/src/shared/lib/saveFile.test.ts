import { expect, it } from "vitest";

import { pictureName } from "./saveFile";

it("[UT-WEB-032] names a saved picture after the product, with nothing a file name cannot hold", () => {
  const names = ["Mustard oil (500 g)", "সরিষার তেল", "../../etc", "<!>"].map((product) => pictureName(product, "fb"));
  expect(names).toEqual(["mustard-oil-500-g-fb.png", "সরিষার-তেল-fb.png", "etc-fb.png", "ad-fb.png"]);
});
