import { describe, expect, it } from "vitest";

import { transitionTypes } from "./router";

describe("the direction of a page change", () => {
  it("[UT-WEB-003] goes forward when the next page is deeper in the app", () => {
    expect(transitionTypes("/", "/dashboard")).toEqual(["forward"]);
    expect(transitionTypes("/dashboard", "/create")).toEqual(["forward"]);
  });

  it("[UT-WEB-003] goes back when the next page is higher up", () => {
    expect(transitionTypes("/create", "/dashboard")).toEqual(["back"]);
    expect(transitionTypes("/dashboard/", "/")).toEqual(["back"]);
  });

  it("[UT-WEB-003] rises gently between pages of the same level and does nothing on the same page", () => {
    expect(transitionTypes("/create", "/profile")).toEqual(["level"]);
    expect(transitionTypes("/profile", "/profile")).toEqual([]);
  });
});
