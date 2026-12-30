import { type AnyRoute, createRootRoute, createRoute, createRouter } from "@tanstack/react-router";

import { adminRoutes } from "@/features/admin";
import { adsRoutes } from "@/features/ads";
import { authRoutes, guards, redirectOldLinks } from "@/features/auth";
import { brandsRoutes } from "@/features/brands";
import { briefsRoutes } from "@/features/briefs";
import { editorRoutes } from "@/features/editor";
import { homeRoutes } from "@/features/home";
import { productsRoutes } from "@/features/products";
import { profileRoutes } from "@/features/profile";
import type { FeatureRoute } from "@/shared/lib/featureRoute";

import { AppFrame } from "./AppFrame";
import { ErrorScreen } from "./ErrorScreen";
import { NotFound, PendingPage, RootLayout } from "./Layout";

const rootRoute = createRootRoute({ component: RootLayout, notFoundComponent: NotFound });

// The top bar stays in place while the pages inside it change.
const frameRoute = createRoute({ getParentRoute: () => rootRoute, id: "framed", component: AppFrame });

const under =
  (getParentRoute: () => AnyRoute) =>
  ({ path, component, access }: FeatureRoute) =>
    createRoute({
      getParentRoute,
      path,
      component,
      beforeLoad: access ? guards[access] : path === "/" ? redirectOldLinks : undefined,
      // A guard waits for the server, which may be waking up: say so rather than leave the window empty.
      ...(access ? { pendingComponent: PendingPage, pendingMs: 1000 } : {}),
    });

// Each feature lists its own pages; the router only puts them together.
const pages = [
  ...homeRoutes,
  ...authRoutes,
  ...brandsRoutes,
  ...productsRoutes,
  ...briefsRoutes,
  ...adsRoutes,
  ...editorRoutes,
  ...profileRoutes,
  ...adminRoutes,
];
const routeTree = rootRoute.addChildren([
  ...pages.filter(({ framed }) => !framed).map(under(() => rootRoute)),
  frameRoute.addChildren(pages.filter(({ framed }) => framed).map(under(() => frameRoute))),
]);

/** How "deep" a page is in the app: the home page is the top, the dashboard is one step in, the working pages two. */
const DEPTH: Record<string, number> = {
  "/": 0,
  "/dashboard": 1,
  "/brands": 2,
  "/products": 2,
  "/briefs": 2,
  "/ads": 2, // the page of one ad, /ads/7
  "/create": 2,
  "/profile": 2,
  "/admin": 2,
};
const depthOf = (pathname: string) => DEPTH[/^\/[^/]*/.exec(pathname)?.[0] ?? "/"] ?? 1;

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

/** The one router of the app: every page, and how the change between two pages looks. */
export const router = createRouter({
  routeTree,
  scrollRestoration: true,
  defaultErrorComponent: ErrorScreen,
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
