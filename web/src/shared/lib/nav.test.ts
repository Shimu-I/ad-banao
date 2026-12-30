import { describe, expect, it } from "vitest";

import { appLinkTarget, SAME_PAGE } from "@/shared/lib/nav";

const link = (href: string, extra: Partial<HTMLAnchorElement> = {}) =>
  Object.assign(document.createElement("a"), { href }, extra);
const click = (init: MouseEventInit = {}) => new MouseEvent("click", { button: 0, cancelable: true, ...init });

describe("appLinkTarget", () => {
  it("[UT-WEB-004] takes a link to another page of the app", () => {
    expect(appLinkTarget(link("/create?ad=3#x"), click())).toBe("/create?ad=3#x");
  });
  it("[UT-WEB-005] leaves new-tab, download, outside and modified clicks to the browser", () => {
    expect(appLinkTarget(link("/create", { target: "_blank" }), click())).toBeNull();
    expect(appLinkTarget(link("/create", { download: "a" }), click())).toBeNull();
    expect(appLinkTarget(link("https://example.com/create"), click())).toBeNull();
    expect(appLinkTarget(link("/api/v1/x"), click())).toBeNull();
    expect(appLinkTarget(link("/create"), click({ ctrlKey: true }))).toBeNull();
    expect(appLinkTarget(null)).toBeNull();
  });
  it("[UT-WEB-006] does not reload the page that is already open", () => {
    window.history.pushState({}, "", "/dashboard");
    expect(appLinkTarget(link("/dashboard"), click())).toBe(SAME_PAGE);
    expect(appLinkTarget(link("/dashboard#top"), click())).toBeNull();
  });
  it("[UT-WEB-005] leaves a file made in the browser alone, though it has the origin of the app", () => {
    expect(appLinkTarget(link(`blob:${window.location.origin}/1b9d6bcd`), click())).toBeNull();
  });
});
