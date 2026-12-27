import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The account page. TODO(P4-12): replace the old page. */
export const profileRoutes: FeatureRoute[] = [
  { path: "/profile", component: lazyRouteComponent(() => import("@/pages/Profile"), "Profile"), access: "signed-in" },
];
