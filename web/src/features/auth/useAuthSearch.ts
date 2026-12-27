import { useSearch } from "@tanstack/react-router";

import { go } from "@/shared/lib/nav";

import { readAuthSearch, returnPath, type SignInReason } from "./returnPath";

/** What a sign-in page needs from its address. */
export interface AuthAddress {
  reason: SignInReason | undefined;
  /** Opens the page the person wanted. */
  goOn: () => void;
  /** The address of another sign-in page that keeps the page the person wanted. */
  linkTo: (path: "/signin" | "/signup") => string;
}

/**
 * Reads the address of a sign-in page.
 *
 * @param fallback - The page to open when the address names none.
 */
export function useAuthSearch(fallback?: string): AuthAddress {
  const { next, reason } = readAuthSearch(useSearch({ strict: false }));
  return {
    reason,
    goOn: () => {
      go(`/next${returnPath(next, fallback)}`);
    },
    linkTo: (path) => `/next${path}${next ? `?${new URLSearchParams({ next }).toString()}` : ""}`,
  };
}
