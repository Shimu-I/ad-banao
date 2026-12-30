import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** Create and edit an ad. */
export const editorRoutes: FeatureRoute[] = [
  {
    path: "/create",
    component: lazyRouteComponent(() => import("./Create"), "Create"),
    access: "confirmed",
    framed: true,
  },
];
