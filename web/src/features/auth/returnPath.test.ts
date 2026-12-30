import { describe, expect, it } from "vitest";

import { readAuthSearch, returnPath } from "./returnPath";

describe("the page to go back to after signing in", () => {
  it.each(["/create?ad=3", "/profile", "/admin#users"])("[UT-WEB-017] keeps %s", (next) => {
    expect(returnPath(next)).toBe(next);
  });

  it.each([
    "https://evil.example/",
    "//evil.example/create",
    "/\\evil.example",
    "/\t/evil.example",
    "javascript:alert(1)",
    "create",
    "",
    undefined,
    7,
  ])("[UT-WEB-017] never follows %s", (next) => {
    expect(returnPath(next)).toBe("/dashboard");
  });

  it.each(["/signin", "/signup?next=/signin", "/verify-email", "/admin-login"])(
    "[UT-WEB-017] does not go round to %s",
    (next) => {
      expect(returnPath(next, "/admin")).toBe("/admin");
    },
  );

  it("[UT-WEB-017] reads only what it knows from an address", () => {
    expect(readAuthSearch({ next: "/create", reason: "expired", other: 1 })).toEqual({
      next: "/create",
      reason: "expired",
    });
    expect(readAuthSearch({ next: 3, reason: "<b>" })).toEqual({ next: undefined, reason: undefined });
  });
});
