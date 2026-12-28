import type { RouteComponent } from "@tanstack/react-router";

/**
 * Who may open a page. The router checks it before the page loads:
 * - `signed-in`: anyone with an account;
 * - `confirmed`: an account whose email address is confirmed;
 * - `unconfirmed`: only for confirming the address; others are sent on;
 * - `admin`: someone signed in, else the admin sign-in page opens (the console itself refuses people who are no admin);
 * - `signed-out`: for signing in; others are sent on.
 */
export type Access = "signed-in" | "confirmed" | "unconfirmed" | "admin" | "signed-out";

/** One page a feature offers to the router (`src/app/router.tsx`). */
export interface FeatureRoute {
  /** The address under `/next`, such as "/profile". */
  path: `/${string}`;
  /** The page; `lazyRouteComponent` keeps it in a file of its own, fetched when first needed. */
  component: RouteComponent;
  /** Who may open it; everybody when left out. */
  access?: Access;
  /** Shows the page inside the app's top bar (`src/app/AppFrame.tsx`); the old pages bring their own. */
  framed?: true;
}
