import { describe, expect, it } from "vitest";

import { router } from "./router";

const ADDRESSES = [
  "/",
  "/admin",
  "/admin-login",
  "/admin/activity",
  "/admin/analytics",
  "/admin/notifications",
  "/admin/reports",
  "/admin/users",
  "/admin/users/$userId",
  "/ads/$adId",
  "/brands",
  "/briefs",
  "/briefs/$briefId",
  "/create",
  "/dashboard",
  "/forgot",
  "/privacy",
  "/products",
  "/profile",
  "/reset",
  "/signin",
  "/signup",
  "/terms",
  "/verify-email",
];

describe("the pages of the app", () => {
  it("[UT-WEB-009] answers at the same addresses as before the features listed their own routes", () => {
    expect(Object.keys(router.routesByPath).sort()).toEqual(ADDRESSES);
  });

  it.each(ADDRESSES)("[UT-WEB-009] %s has a page that loads", async (address) => {
    const route = Object.entries(router.routesByPath).find(([path]) => path === address)?.[1];
    const component = route?.options.component;
    expect(component).toBeTypeOf("function");
    // A page in a file of its own is fetched by `preload`, which fails when the file or the name in it is wrong.
    if (component && "preload" in component) await expect(component.preload?.()).resolves.not.toThrow();
  });
});
