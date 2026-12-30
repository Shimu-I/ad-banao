import { lazyRouteComponent } from "@tanstack/react-router";

import type { FeatureRoute } from "@/shared/lib/featureRoute";

const page = (path: FeatureRoute["path"], component: FeatureRoute["component"]): FeatureRoute => ({
  path,
  component,
  access: "admin",
  framed: true,
});

/** The admin console: numbers, users, the activity log, messages and problem reports. */
export const adminRoutes: FeatureRoute[] = [
  page(
    "/admin",
    lazyRouteComponent(() => import("./OverviewPage"), "OverviewPage"),
  ),
  page(
    "/admin/users",
    lazyRouteComponent(() => import("./UsersPage"), "UsersPage"),
  ),
  page(
    "/admin/users/$userId",
    lazyRouteComponent(() => import("./UserPage"), "UserPage"),
  ),
  page(
    "/admin/activity",
    lazyRouteComponent(() => import("./ActivityPage"), "ActivityPage"),
  ),
  page(
    "/admin/analytics",
    lazyRouteComponent(() => import("./AnalyticsPage"), "AnalyticsPage"),
  ),
  page(
    "/admin/notifications",
    lazyRouteComponent(() => import("./MessagesPage"), "MessagesPage"),
  ),
  page(
    "/admin/reports",
    lazyRouteComponent(() => import("./ReportsPage"), "ReportsPage"),
  ),
];
