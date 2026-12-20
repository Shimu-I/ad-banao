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

const routeTree = rootRoute.addChildren([
  homeRoute,
  page(
    "/legacy/home",
    lazy(() => import("@/legacy/LegacyHome"), "LegacyHome"),
  ),
  page(
    "/hero-preview",
    lazy(() => import("@/pages/hero-new/HeroNew"), "HeroPreview"),
  ), // the new hero on its own
  page(
    "/privacy",
    lazy(() => import("@/pages/Privacy"), "Privacy"),
  ),
  page(
    "/terms",
    lazy(() => import("@/pages/Terms"), "Terms"),
  ),
  page(
    "/forgot",
    lazy(() => import("@/pages/PasswordReset"), "ForgotPassword"),
  ),
  page(
    "/reset",
    lazy(() => import("@/pages/PasswordReset"), "ResetPassword"),
  ),
  page(
    "/profile",
    lazy(() => import("@/pages/Profile"), "Profile"),
  ),
  page(
    "/legacy/profile",
    lazy(() => import("@/legacy/pages"), "LegacyProfile"),
  ),
  page(
    "/dashboard",
    lazy(() => import("@/pages/Dashboard"), "Dashboard"),
  ),
  page(
    "/legacy/dashboard",
    lazy(() => import("@/legacy/pages"), "LegacyDashboard"),
  ),
  page(
    "/create",
    lazy(() => import("@/pages/Create"), "Create"),
  ),
  page(
    "/legacy/create",
    lazy(() => import("@/legacy/pages"), "LegacyCreate"),
  ),
  page(
    "/admin-login",
    lazy(() => import("@/pages/AdminLogin"), "AdminLogin"),
  ),
  page(
    "/legacy/admin-login",
    lazy(() => import("@/legacy/pages"), "LegacyAdminLogin"),
  ), // the old copy, kept only so scripts/visual_pages.py can compare it with the React page
  page(
    "/admin",
    lazy(() => import("@/pages/Admin"), "Admin"),
  ),
  page(
    "/legacy/admin",
    lazy(() => import("@/legacy/pages"), "LegacyAdmin"),
  ),
]);

export const router = createRouter({
  routeTree,
  basepath: "/next",
  scrollRestoration: true,
  // The old page stays on screen until the next one is ready, so there is no spinner or blank flash in between.
  defaultPendingMs: 4000,
  defaultPreload: "intent",
  defaultPreloadDelay: 30,
  // A short cross-fade between pages. The browser skips it when the person asked for less motion (see styles.css).
  defaultViewTransition: true,
});

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
