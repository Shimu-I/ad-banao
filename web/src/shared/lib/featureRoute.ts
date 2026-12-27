import type { RouteComponent } from "@tanstack/react-router";

/** One page a feature offers to the router (`src/app/router.tsx`). */
export interface FeatureRoute {
  /** The address under `/next`, such as "/profile". */
  path: `/${string}`;
  /** The page; `lazyRouteComponent` keeps it in a file of its own, fetched when first needed. */
  component: RouteComponent;
}
