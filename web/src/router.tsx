import type { ReactElement } from "react";
import { createRootRoute, createRoute, createRouter, lazyRouteComponent, Outlet } from "@tanstack/react-router";

import { Home } from "@/pages/Home";

function NotFound() {
  return (
    <main className="mx-auto max-w-2xl px-4 py-24 text-center">
      <h1 className="text-4xl font-semibold">404</h1>
      <p className="mt-3 text-fg-soft">This page does not exist.</p>
      <a href="/next/" className="mt-6 inline-block font-sans font-semibold text-outline underline">
        AdBanao
      </a>
    </main>
  );
}

// Every page except Home is its own file, fetched when first needed: on hover, on idle (see prefetch.ts) or on click.
const lazy = (load: () => Promise<Record<string, unknown>>, name: string) =>
  lazyRouteComponent(load as () => Promise<{ default: never }>, name as "default");

const rootRoute = createRootRoute({ component: Outlet, notFoundComponent: NotFound });
const homeRoute = createRoute({ getParentRoute: () => rootRoute, path: "/", component: Home });

const page = (path: string, component: ReturnType<typeof lazy> | (() => ReactElement)) =>
  createRoute({ getParentRoute: () => rootRoute, path, component: component as () => ReactElement });

// path, the file that holds the page, the page's name in that file. The /legacy/* pages are the old copies, kept only so
// scripts/visual_pages.py can compare them with the React pages.
const PAGES: Array<[string, () => Promise<Record<string, unknown>>, string]> = [
  ["/legacy/home", () => import("@/legacy/LegacyHome"), "LegacyHome"],
  ["/hero-preview", () => import("@/pages/hero-new/HeroNew"), "HeroPreview"], // the new hero on its own
  ["/privacy", () => import("@/pages/Privacy"), "Privacy"],
  ["/terms", () => import("@/pages/Terms"), "Terms"],
  ["/forgot", () => import("@/pages/PasswordReset"), "ForgotPassword"],
  ["/reset", () => import("@/pages/PasswordReset"), "ResetPassword"],
  ["/profile", () => import("@/pages/Profile"), "Profile"],
  ["/legacy/profile", () => import("@/legacy/pages"), "LegacyProfile"],
  ["/dashboard", () => import("@/pages/Dashboard"), "Dashboard"],
  ["/legacy/dashboard", () => import("@/legacy/pages"), "LegacyDashboard"],
  ["/create", () => import("@/pages/Create"), "Create"],
  ["/legacy/create", () => import("@/legacy/pages"), "LegacyCreate"],
  ["/admin-login", () => import("@/pages/AdminLogin"), "AdminLogin"],
  ["/legacy/admin-login", () => import("@/legacy/pages"), "LegacyAdminLogin"],
  ["/admin", () => import("@/pages/Admin"), "Admin"],
  ["/legacy/admin", () => import("@/legacy/pages"), "LegacyAdmin"],
];

const routeTree = rootRoute.addChildren([
  homeRoute,
  ...PAGES.map(([path, load, name]) => page(path, lazy(load, name))),
]);

/** How "deep" a page is in the app: the home page is the top, the dashboard is one step in, the working pages two. */
const DEPTH: Record<string, number> = { "/": 0, "/dashboard": 1, "/create": 2, "/profile": 2, "/admin": 2 };
const depthOf = (pathname: string) => DEPTH[pathname.replace(/^\/next/, "").replace(/(.)\/$/, "$1") || "/"] ?? 1;

/**
 * The kind of page change, which styles.css turns into a direction: going deeper slides in from the right, going back
 * slides in from the left, and a move between pages of the same level rises gently. Same page (a hash or a query) = none.
 */
export function transitionTypes(from: string, to: string): string[] {
  if (from === to) return [];
  const a = depthOf(from);
  const b = depthOf(to);
  return [b > a ? "forward" : b < a ? "back" : "level"];
}

export const router = createRouter({
  routeTree,
  basepath: "/next",
  scrollRestoration: true,
  // The old page stays on screen until the next one is ready, so there is no spinner or blank flash in between.
  defaultPendingMs: 4000,
  defaultPreload: "intent",
  defaultPreloadDelay: 30,
  // One transition for every page change (the look is in styles.css). The browser skips it when the person asked for
  // less motion, and it never waits for anything: the next page is shown as soon as it is ready.
  defaultViewTransition: {
    types: ({ fromLocation, toLocation }) =>
      fromLocation ? transitionTypes(fromLocation.pathname, toLocation.pathname) : [],
  },
});

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
