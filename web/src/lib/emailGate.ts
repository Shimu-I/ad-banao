/** Small helpers for the "confirm your email" box (components/EmailGate.tsx). */

import { apiBase, ApiError, detailOf } from "@/legacy/pages/adsApi";
import { readServerError } from "@/shared/api/apiError";

export type Doer = (path: string, body?: unknown) => Promise<unknown>;

/** POST to the API as the signed-in person. Throws ApiError with the server's message. */
export function makePost(fetchFn: typeof fetch = (...a) => fetch(...a), base: string = apiBase()): Doer {
  return async (path, body) => {
    const res = await fetchFn(base + path, {
      method: "POST",
      credentials: "include",
      headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (res.status === 204) return null;
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new ApiError(res.status, detailOf(readServerError(data)));
    return data;
  };
}

export const CONFIRMED_KEY = "adbanao.emailConfirmed";

/** True once after a code was accepted, so the page that reloads can say the email is confirmed. */
export function takeConfirmedNotice(storage: Storage = sessionStorage): boolean {
  const on = storage.getItem(CONFIRMED_KEY) === "1";
  storage.removeItem(CONFIRMED_KEY);
  return on;
}
