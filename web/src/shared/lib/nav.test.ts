import { describe, expect, it } from "vitest";

import { appLinkTarget, SAME_PAGE } from "@/shared/lib/nav";

const link = (href: string, extra: Partial<HTMLAnchorElement> = {}) =>
  Object.assign(document.createElement("a"), { href }, extra);
const click = (init: MouseEventInit = {}) => new MouseEvent("click", { button: 0, cancelable: true, ...init });

describe("appLinkTarget", () => {
  it("[UT-WEB-004] takes a link to another page of the app", () => {
    expect(appLinkTarget(link("/next/create?ad=3#x"), click())).toBe("/next/create?ad=3#x");
  });
  it("[UT-WEB-005] leaves new-tab, download, outside and modified clicks to the browser", () => {
    expect(appLinkTarget(link("/next/create", { target: "_blank" }), click())).toBeNull();
    expect(appLinkTarget(link("/next/create", { download: "a" }), click())).toBeNull();
    expect(appLinkTarget(link("https://example.com/next/create"), click())).toBeNull();
    expect(appLinkTarget(link("/api/v1/x"), click())).toBeNull();
    expect(appLinkTarget(link("/next/create"), click({ ctrlKey: true }))).toBeNull();
    expect(appLinkTarget(null)).toBeNull();
  });
  it("[UT-WEB-006] does not reload the page that is already open", () => {
    window.history.pushState({}, "", "/next/dashboard");
    expect(appLinkTarget(link("/next/dashboard"), click())).toBe(SAME_PAGE);
    expect(appLinkTarget(link("/next/dashboard#top"), click())).toBeNull();
  });
});
