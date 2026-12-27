import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The admin console. TODO(P4-10): replace the old page. */
export const adminRoutes: FeatureRoute[] = [
  { path: "/admin", component: lazyRouteComponent(() => import("@/pages/Admin"), "Admin"), access: "admin" },
];
