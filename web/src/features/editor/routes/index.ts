import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** Create and edit an ad. TODO(P4-07): replace the old page. */
export const editorRoutes: FeatureRoute[] = [
  { path: "/create", component: lazyRouteComponent(() => import("@/pages/Create"), "Create"), access: "confirmed" },
];
