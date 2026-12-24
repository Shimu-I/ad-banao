/**
 * CSRF double-submit (P2-12): the API sets a `csrf_token` cookie the page may read, and every request that changes
 * something must send it back in the `X-CSRF-Token` header. One wrapper around `fetch`, installed once at start-up,
 * does it for every page, so no call site has to remember it.
 */

const COOKIE = "csrf_token";
const HEADER = "X-CSRF-Token";
const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

/**
 * Reads the CSRF token from the cookie jar.
 * @returns The token, or null when the API has not set one yet.
 */
export function readCsrfToken(cookies: string = document.cookie): string | null {
  for (const part of cookies.split(";")) {
    const [name, ...value] = part.trim().split("=");
    if (name === COOKIE) return decodeURIComponent(value.join("="));
  }
  return null;
}

function target(input: RequestInfo | URL): { url: URL; method: string | null } {
  if (input instanceof Request) return { url: new URL(input.url, window.location.href), method: input.method };
  return { url: new URL(String(input), window.location.href), method: null };
}

/**
 * Wraps `fetch` so unsafe requests to the API carry the CSRF header. Other sites are left alone (the dev API on another port of the same host is not another site), so the token
 * never goes to another site.
 * @param base The fetch to wrap.
 * @returns The wrapped fetch.
 */
export function withCsrf(base: typeof fetch): typeof fetch {
  return (input, init) => {
    const { url, method: inputMethod } = target(input);
    const method = (init?.method ?? inputMethod ?? "GET").toUpperCase();
    const token = readCsrfToken();
    if (SAFE.has(method) || !token || !url.pathname.startsWith("/api/") || url.hostname !== window.location.hostname)
      return base(input, init);
    const headers = new Headers(init?.headers ?? (input instanceof Request ? input.headers : undefined));
    if (!headers.has(HEADER)) headers.set(HEADER, token);
    return base(input, { ...init, headers });
  };
}

/** Installs the wrapper on `window.fetch`; calling it twice does nothing the second time. */
export function installCsrf(): void {
  const marked = window.fetch as typeof fetch & { csrf?: true };
  if (marked.csrf) return;
  const wrapped = withCsrf(window.fetch.bind(window)) as typeof fetch & { csrf?: true };
  wrapped.csrf = true;
  window.fetch = wrapped;
}
