import { describe, expect, it, vi } from "vitest";

import { installCsrf, readCsrfToken, withCsrf } from "./csrf";

function fakeFetch() {
  return vi.fn<typeof fetch>(async () => new Response("{}"));
}

function sentHeaders(spy: ReturnType<typeof fakeFetch>): Headers {
  return new Headers(spy.mock.calls[0]?.[1]?.headers);
}

describe("readCsrfToken", () => {
  it("[SEC-CSRF-001] finds the token among other cookies", () => {
    expect(readCsrfToken("a=1; csrf_token=abc_-123; b=2")).toBe("abc_-123");
  });

  it("[SEC-CSRF-001] returns null when there is no token", () => {
    expect(readCsrfToken("a=1")).toBeNull();
  });
});

describe("withCsrf", () => {
  it("[SEC-CSRF-001] adds the header to a POST to the API", async () => {
    document.cookie = "csrf_token=tok1";
    const spy = fakeFetch();
    await withCsrf(spy)("/api/v1/ads", { method: "POST" });
    expect(sentHeaders(spy).get("X-CSRF-Token")).toBe("tok1");
  });

  it.each(["PATCH", "PUT", "DELETE"])("[SEC-CSRF-001] adds the header to a %s", async (method) => {
    document.cookie = "csrf_token=tok2";
    const spy = fakeFetch();
    await withCsrf(spy)("/api/v1/ads/1", { method });
    expect(sentHeaders(spy).get("X-CSRF-Token")).toBe("tok2");
  });

  it("[SEC-CSRF-001] keeps the headers the caller set", async () => {
    document.cookie = "csrf_token=tok3";
    const spy = fakeFetch();
    await withCsrf(spy)("/api/v1/ads", { method: "POST", headers: { "Content-Type": "application/json" } });
    expect(sentHeaders(spy).get("Content-Type")).toBe("application/json");
    expect(sentHeaders(spy).get("X-CSRF-Token")).toBe("tok3");
  });

  it("[SEC-CSRF-001] leaves a GET alone", async () => {
    document.cookie = "csrf_token=tok4";
    const spy = fakeFetch();
    await withCsrf(spy)("/api/v1/ads");
    expect(sentHeaders(spy).has("X-CSRF-Token")).toBe(false);
  });

  it("[SEC-CSRF-001] never sends the token to another site", async () => {
    document.cookie = "csrf_token=tok5";
    const spy = fakeFetch();
    await withCsrf(spy)("https://example.com/api/v1/x", { method: "POST" });
    expect(sentHeaders(spy).has("X-CSRF-Token")).toBe(false);
  });

  it("[SEC-CSRF-001] sends nothing extra when the cookie is not there yet", async () => {
    document.cookie = "csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
    const spy = fakeFetch();
    await withCsrf(spy)("/api/v1/auth/sign-up", { method: "POST" });
    expect(sentHeaders(spy).has("X-CSRF-Token")).toBe(false);
  });
});

describe("installCsrf", () => {
  it("[SEC-CSRF-001] wraps window.fetch only once", () => {
    installCsrf();
    const first = window.fetch;
    installCsrf();
    expect(window.fetch).toBe(first);
  });
});
