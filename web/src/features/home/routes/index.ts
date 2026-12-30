import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

import { Home } from "./Home";

/** The public pages. Home is in the first file the browser loads; the others are fetched when needed. */
export const homeRoutes: FeatureRoute[] = [
  { path: "/", component: Home },
  { path: "/privacy", component: lazyRouteComponent(() => import("./Privacy"), "Privacy") },
  { path: "/terms", component: lazyRouteComponent(() => import("./Terms"), "Terms") },
];
