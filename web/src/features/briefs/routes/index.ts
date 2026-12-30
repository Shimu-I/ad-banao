import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The briefs and the audiences of the signed-in person. */
export const briefsRoutes: FeatureRoute[] = [
  {
    path: "/briefs",
    component: lazyRouteComponent(() => import("./Briefs"), "Briefs"),
    access: "confirmed",
    framed: true,
  },
];
