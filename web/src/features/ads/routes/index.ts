import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The dashboard with the saved ads. TODO(P4-09): replace the old page. */
export const adsRoutes: FeatureRoute[] = [
  {
    path: "/dashboard",
    component: lazyRouteComponent(() => import("@/pages/Dashboard"), "Dashboard"),
    access: "confirmed",
  },
];
