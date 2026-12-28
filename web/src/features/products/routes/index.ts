import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The products of the signed-in person. */
export const productsRoutes: FeatureRoute[] = [
  {
    path: "/products",
    component: lazyRouteComponent(() => import("./Products"), "Products"),
    access: "confirmed",
    framed: true,
  },
];
