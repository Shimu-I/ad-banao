import { describe, expect, it } from "vitest";

import { transitionTypes } from "./router";

describe("the direction of a page change", () => {
  it("[UT-WEB-003] goes forward when the next page is deeper in the app", () => {
    expect(transitionTypes("/next/", "/next/dashboard")).toEqual(["forward"]);
    expect(transitionTypes("/next/dashboard", "/next/create")).toEqual(["forward"]);
  });

  it("[UT-WEB-003] goes back when the next page is higher up", () => {
    expect(transitionTypes("/next/create", "/next/dashboard")).toEqual(["back"]);
    expect(transitionTypes("/next/dashboard/", "/next")).toEqual(["back"]);
  });

  it("[UT-WEB-003] rises gently between pages of the same level and does nothing on the same page", () => {
    expect(transitionTypes("/next/create", "/next/profile")).toEqual(["level"]);
    expect(transitionTypes("/next/profile", "/next/profile")).toEqual([]);
  });
});
