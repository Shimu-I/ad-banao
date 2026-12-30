import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The gallery of saved ads, and the page of one ad where it is checked, approved and shared. */
export const adsRoutes: FeatureRoute[] = [
  {
    path: "/dashboard",
    component: lazyRouteComponent(() => import("./Gallery"), "Gallery"),
    access: "confirmed",
    framed: true,
  },
  {
    path: "/ads/$adId",
    component: lazyRouteComponent(() => import("./AdDetails"), "AdDetails"),
    access: "confirmed",
    framed: true,
  },
];
