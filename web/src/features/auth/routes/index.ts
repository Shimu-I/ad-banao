import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

/** Signing in and up, confirming the address, a new password, and the admins' own sign-in. */
export const authRoutes: FeatureRoute[] = [
  { path: "/signin", component: lazyRouteComponent(() => import("./SignIn"), "SignIn"), access: "signed-out" },
  { path: "/signup", component: lazyRouteComponent(() => import("./SignUp"), "SignUp"), access: "signed-out" },
  {
    path: "/verify-email",
    component: lazyRouteComponent(() => import("./VerifyEmail"), "VerifyEmail"),
    access: "unconfirmed",
  },
  { path: "/forgot", component: lazyRouteComponent(() => import("./ForgotPassword"), "ForgotPassword") },
  { path: "/reset", component: lazyRouteComponent(() => import("./ResetPassword"), "ResetPassword") },
  { path: "/admin-login", component: lazyRouteComponent(() => import("./AdminSignIn"), "AdminSignIn") },
];
