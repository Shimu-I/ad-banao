/** Pages that never are a place to go back to: they would send the person on again. */
const SIGN_IN_PAGES = new Set(["/signin", "/signup", "/verify-email", "/admin-login"]);

/**
 * Where to go after signing in: the page the person wanted, or `fallback`. The address comes from the link, so anyone
 * can write it: only a path inside this app is followed, never another site.
 *
 * @param next - The `next` part of the address, such as "/create?ad=3".
 * @param fallback - The page to open when there is no usable path.
 * @returns A path under `/next`, such as "/create?ad=3".
 */
export function returnPath(next: unknown, fallback = "/dashboard"): string {
  if (typeof next !== "string" || !next.startsWith("/")) return fallback;
  let url: URL;
  try {
    url = new URL(next, window.location.origin); // reads "//evil.example" and "/\evil.example" as the browser would
  } catch {
    return fallback;
  }
  if (url.origin !== window.location.origin || SIGN_IN_PAGES.has(url.pathname)) return fallback;
  return url.pathname + url.search + url.hash;
}

/** Why the sign-in page opened, when it was not the person's own click. */
export type SignInReason = "expired" | "suspended" | "link";

/** What the address of a sign-in page may carry. */
export interface AuthSearch {
  /** The page to open afterwards; read it with {@link returnPath}. */
  next?: string;
  reason?: SignInReason;
}

const REASONS: readonly unknown[] = ["expired", "suspended", "link"] satisfies SignInReason[];

/** The known parts of an address's search; anything else in it is left out. */
export function readAuthSearch(search: Record<string, unknown>): AuthSearch {
  return {
    next: typeof search.next === "string" ? search.next : undefined,
    reason: REASONS.includes(search.reason) ? (search.reason as SignInReason) : undefined,
  };
}
