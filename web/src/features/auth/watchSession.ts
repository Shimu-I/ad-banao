import { endSession } from "./session";

/** Their refusals are about what was typed, not about the session. */
const OWN_ANSWERS = ["/api/v1/auth/login", "/api/v1/auth/admin-login", "/api/v1/auth/logout"];

function pathOf(input: RequestInfo | URL): string {
  const url = new URL(input instanceof Request ? input.url : String(input), window.location.href);
  return url.origin === window.location.origin ? url.pathname : "";
}

/** Whether the API refused because an admin suspended the account; it has no code of its own for that. */
async function saysSuspended(response: Response): Promise<boolean> {
  return response.status === 403 && /account has been suspended/i.test(await response.clone().text());
}

/**
 * Wraps `fetch` so that any call that finds the session gone ends it here too, whichever page made the call.
 *
 * @param base - The fetch to wrap.
 * @param onEnded - Called once when somebody was signed in and no longer is.
 */
export function withSessionWatch(base: typeof fetch, onEnded: () => void): typeof fetch {
  return async (input, init) => {
    const response = await base(input, init);
    const path = pathOf(input);
    if (!path.startsWith("/api/v1/") || OWN_ANSWERS.includes(path)) return response;
    if (response.status === 401 && endSession("expired")) onEnded();
    else if ((await saysSuspended(response)) && endSession("suspended")) onEnded();
    return response;
  };
}

/** Installs {@link withSessionWatch} on `window.fetch`, once, at start-up. */
export function installSessionWatch(onEnded: () => void): void {
  window.fetch = withSessionWatch(window.fetch.bind(window), onEnded);
}
