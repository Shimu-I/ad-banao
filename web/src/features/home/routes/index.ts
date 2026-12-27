import { lazyRouteComponent } from "@tanstack/react-router";

import { Home } from "@/pages/Home";
import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The public pages. Home is in the first file the browser loads; the others are fetched when needed. TODO(P4-05): replace the old pages. */
export const homeRoutes: FeatureRoute[] = [
  { path: "/", component: Home },
  { path: "/hero-preview", component: lazyRouteComponent(() => import("@/pages/hero-new/HeroNew"), "HeroPreview") },
  { path: "/privacy", component: lazyRouteComponent(() => import("@/pages/Privacy"), "Privacy") },
  { path: "/terms", component: lazyRouteComponent(() => import("@/pages/Terms"), "Terms") },
];
