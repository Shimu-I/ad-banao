import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** Password pages. TODO(P4-04): replace the old pages; sign-in and sign-up move here from the home page. */
export const authRoutes: FeatureRoute[] = [
  { path: "/forgot", component: lazyRouteComponent(() => import("@/pages/PasswordReset"), "ForgotPassword") },
  { path: "/reset", component: lazyRouteComponent(() => import("@/pages/PasswordReset"), "ResetPassword") },
];
