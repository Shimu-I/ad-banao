import { queryOptions } from "@tanstack/react-query";

import { ApiError, client, unwrap } from "@/shared/api/client";
import { queryClient } from "@/shared/api/queryClient";
import { queryKeys } from "@/shared/api/queryKeys";
import type { components } from "@/shared/api/schema";

import type { SignInReason } from "./returnPath";

/** The signed-in person, as the API describes them. */
export type User = components["schemas"]["UserRead"];

/** Why the last session ended, until the sign-in page has said so. */
let endedBecause: SignInReason | undefined;

const isSuspension = (error: unknown): boolean =>
  error instanceof ApiError && error.status === 403 && /suspended/i.test(error.message);

/** Who is signed in; null for a visitor. */
export const meQuery = queryOptions({
  queryKey: queryKeys.me,
  queryFn: async (): Promise<User | null> => {
    try {
      return await unwrap(client.GET("/api/v1/users/me"));
    } catch (error) {
      if (isSuspension(error)) endedBecause = "suspended";
      else if (!(error instanceof ApiError && error.status === 401)) throw error;
      return null;
    }
  },
});

/** Who is signed in, asked at most twice a minute; null for a visitor. */
export const currentUser = (): Promise<User | null> => queryClient.query(meQuery);

/** Whether this browser signed in on the admin page, with the secret word; asked at most twice a minute. */
export const isAdminHere = (): Promise<boolean> =>
  queryClient.query({
    queryKey: [...queryKeys.admin.all, "session"],
    queryFn: async () => {
      try {
        await client.GET("/api/v1/admin/session");
        return true;
      } catch (error) {
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) return false;
        throw error;
      }
    },
  });

/** The person last seen on this tab, without asking the server. */
export const knownUser = (): User | null => queryClient.getQueryData(meQuery.queryKey) ?? null;

/**
 * Records that a person signed in or out. What the cache holds belongs to the person before, so it is emptied. Only the
 * entry that says who is signed in stays, with its new value: a page that is showing it would not notice a new entry.
 *
 * @param user - The person now signed in, or null.
 */
export function startSession(user: User | null): void {
  // An answer still on its way is about the person before.
  void queryClient.cancelQueries({ queryKey: meQuery.queryKey }, { revert: false, silent: true });
  queryClient.setQueryData(meQuery.queryKey, user);
  queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== queryKeys.me[0] });
  queryClient.getMutationCache().clear();
}

/** Records changes to the signed-in person's own account. */
export function updateUser(user: User): void {
  queryClient.setQueryData(meQuery.queryKey, user);
}

/** Ask the server again who is signed in, the next time somebody needs to know. */
export function forgetMe(): void {
  void queryClient.invalidateQueries({ queryKey: meQuery.queryKey, refetchType: "none" });
}

/**
 * The server ended the session: it ran out, or an admin suspended the account.
 *
 * @returns False when nobody was signed in, so there is nothing to tell.
 */
export function endSession(reason: SignInReason): boolean {
  if (!knownUser()) return false;
  startSession(null);
  endedBecause = reason;
  return true;
}

/** Why the last session ended; it is told once. */
export function takeEndedReason(): SignInReason | undefined {
  const reason = endedBecause;
  endedBecause = undefined;
  return reason;
}

/** Sign out. It also counts as signed out here when the server cannot be reached. */
export async function logout(): Promise<void> {
  try {
    await client.POST("/api/v1/auth/logout");
  } finally {
    startSession(null);
  }
}

/** The signed-in person, for the old pages: a visitor is an error there. TODO(P4-12): remove with the old pages. */
export async function me(): Promise<User> {
  const user = await currentUser();
  if (!user) throw new ApiError("Not signed in", 401, "not_signed_in", null);
  return user;
}
