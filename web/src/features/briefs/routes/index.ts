import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** The briefs and the audiences of the signed-in person, and the ads suggested for a brief. */
export const briefsRoutes: FeatureRoute[] = [
  {
    path: "/briefs",
    component: lazyRouteComponent(() => import("./Briefs"), "Briefs"),
    access: "confirmed",
    framed: true,
  },
  {
    path: "/briefs/$briefId",
    component: lazyRouteComponent(() => import("./Variants"), "Variants"),
    access: "confirmed",
    framed: true,
  },
];
