/** Calls the AdBanao API at the page's own address (/api/v1). The sign-in cookie travels automatically. */

import createClient, { type Middleware } from "openapi-fetch";

import { readServerError } from "./apiError";
import { readCsrfToken } from "./csrf";
import type { paths } from "./schema";

/** Where the API lives, for the addresses the typed {@link client} does not make, such as pictures. */
export const API_BASE = "/api/v1";

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

/** A refused request: the server's sentence, its stable code and the id to quote when asking for help. */
export class ApiError extends Error {
  status: number;
  code: string;
  requestId: string | null;
  /** Extra fields of the refusal, or the list of field problems of a "validation_error". */
  details: unknown;

  constructor(message: string, status: number, code: string, requestId: string | null, details: unknown = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }
}

/** The error of a refused answer; `text` is its body, which a proxy may have written instead of the API. */
function toApiError(response: Response, text: string): ApiError {
  let body: unknown = null;
  try {
    body = JSON.parse(text);
  } catch {
    // not JSON: the status and the header's request id still say something
  }
  const { code, message, details, requestId } = readServerError(body);
  return new ApiError(
    message ?? `Request failed (${String(response.status)}).`,
    response.status,
    code ?? "error",
    requestId ?? response.headers.get("X-Request-ID"),
    details,
  );
}

const csrf: Middleware = {
  onRequest({ request }) {
    const token = readCsrfToken();
    if (token && !SAFE_METHODS.has(request.method)) request.headers.set("X-CSRF-Token", token);
    return request;
  },
};

const errors: Middleware = {
  async onResponse({ response }) {
    if (!response.ok) throw toApiError(response, await response.text());
  },
  onError({ error }) {
    if (error instanceof Error && error.name === "AbortError") return error; // a cancelled query, not a failure
    return new ApiError("Cannot reach the server. Check your connection and try again.", 0, "network_error", null);
  },
};

/**
 * The API, typed from its OpenAPI document (`npm run gen:api`): paths, parameters, bodies and answers are checked by
 * TypeScript. A refusal or a lost connection is thrown as an {@link ApiError}, so `error` in the result is never set.
 */
export const client = createClient<paths>({
  baseUrl: window.location.origin,
  fetch: (request) => globalThis.fetch(request), // looked up at each call: main.tsx and the tests replace it
});
client.use(csrf, errors);

/**
 * The body of a typed call, as a query or mutation function needs it.
 *
 * @param call - A call of {@link client}, such as `client.GET("/api/v1/users/me")`.
 * @returns The JSON of the answer; undefined for 204 No Content.
 * @throws ApiError when the server refuses or cannot be reached.
 */
export async function unwrap<T>(call: Promise<{ data?: T }>): Promise<T> {
  return (await call).data as T;
}

/**
 * Send one request to the API without types. TODO(P4-09): the lists of the old dashboard are its last users; move them to {@link client}.
 *
 * @param path - The path after /api/v1, such as "/users/me".
 * @param init - The `fetch` options; a body that is not a form is sent as JSON.
 * @returns The JSON of the answer; undefined for 204 No Content.
 * @throws ApiError when the server refuses.
 */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(API_BASE + path, { ...init, headers });
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  if (!response.ok) throw toApiError(response, text);
  try {
    return (text ? JSON.parse(text) : null) as T;
  } catch {
    return null as T;
  }
}
