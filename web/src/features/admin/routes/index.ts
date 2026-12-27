import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** Admin sign-in and console. TODO(P4-10): replace the old pages. */
export const adminRoutes: FeatureRoute[] = [
  { path: "/admin-login", component: lazyRouteComponent(() => import("@/pages/AdminLogin"), "AdminLogin") },
  { path: "/admin", component: lazyRouteComponent(() => import("@/pages/Admin"), "Admin") },
];
