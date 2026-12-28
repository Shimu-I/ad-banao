import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The brands of the signed-in person. */
export const brandsRoutes: FeatureRoute[] = [
  {
    path: "/brands",
    component: lazyRouteComponent(() => import("./Brands"), "Brands"),
    access: "confirmed",
    framed: true,
  },
];
