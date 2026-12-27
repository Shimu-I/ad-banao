import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

import { Home } from "./Home";

/**
 * The public pages. Home is in the first file the browser loads; the others are fetched when needed.
 * TODO(P4-12): move the notices and the hero preview out of the old pages.
 */
export const homeRoutes: FeatureRoute[] = [
  { path: "/", component: Home },
  { path: "/hero-preview", component: lazyRouteComponent(() => import("@/pages/hero-new/HeroNew"), "HeroPreview") },
  { path: "/privacy", component: lazyRouteComponent(() => import("@/pages/Privacy"), "Privacy") },
  { path: "/terms", component: lazyRouteComponent(() => import("@/pages/Terms"), "Terms") },
];
