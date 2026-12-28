import { redirect } from "@tanstack/react-router";

import type { Access } from "@/shared/lib/featureRoute";

import { type AuthSearch, readAuthSearch, returnPath } from "./returnPath";
import { currentUser, isAdminHere, takeEndedReason } from "./session";

/** What the router tells a guard about the page that is about to open. */
export interface GuardContext {
  location: { href: string; hash: string; search: Record<string, unknown> };
}

type Guard = (context: GuardContext) => Promise<void>;

/** Stops the page and opens `to` in its place. */
function sendTo(to: string, search: AuthSearch & { email_link?: string } = {}): never {
  redirect({ to, search, replace: true, throw: true });
  throw new Error("redirect() throws"); // only tells TypeScript that nothing runs after it
}

/** Opens a path that may have a search and a hash of its own; `href` keeps them as they are written. */
function sendToPath(path: string): never {
  redirect({ href: `/next${path}`, replace: true, throw: true });
  throw new Error("redirect() throws");
}

const signIn = (path: string, next: string): never => sendTo(path, { next, reason: takeEndedReason() });

/** The check in front of each kind of page; see {@link Access}. */
export const guards: Record<Access, Guard> = {
  "signed-in": async ({ location }) => {
    if (!(await currentUser())) signIn("/signin", location.href);
  },
  confirmed: async ({ location }) => {
    const user = await currentUser();
    if (!user) signIn("/signin", location.href);
    else if (user.needs_email_verification) sendTo("/verify-email", { next: location.href });
  },
  unconfirmed: async ({ location }) => {
    const user = await currentUser();
    const { next } = readAuthSearch(location.search);
    if (!user) sendTo("/signin", { next, reason: location.search.email_link === "invalid" ? "link" : undefined });
    else if (!user.needs_email_verification) sendToPath(returnPath(next));
  },
  admin: async ({ location }) => {
    if (!(await currentUser()) || !(await isAdminHere())) signIn("/admin-login", location.href);
  },
  "signed-out": async ({ location }) => {
    if (await currentUser()) sendToPath(returnPath(readAuthSearch(location.search).next));
  },
};

/**
 * Older links to the home page that meant a sign-in page: `#signin` and `#signup`, and the address the API opens when
 * an emailed link no longer works. Every other link to the home page passes.
 */
export function redirectOldLinks({ location }: GuardContext): void {
  if (location.hash === "signin" || location.hash === "signup") sendTo(`/${location.hash}`);
  if (location.search.email_link === "invalid") sendTo("/verify-email", { email_link: "invalid" });
}
