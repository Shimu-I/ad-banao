import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The account page. */
export const profileRoutes: FeatureRoute[] = [
  {
    path: "/profile",
    component: lazyRouteComponent(() => import("./Profile"), "Profile"),
    access: "signed-in",
    framed: true,
  },
];
