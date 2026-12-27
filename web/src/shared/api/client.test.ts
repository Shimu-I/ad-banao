import { afterEach, describe, expect, it, vi } from "vitest";

import { api, ApiError } from "./client";

function respond(status: number, body: unknown, headers: Record<string, string> = {}) {
  return vi.fn().mockResolvedValue(new Response(body === null ? null : JSON.stringify(body), { status, headers }));
}

afterEach(() => vi.unstubAllGlobals());

describe("api", () => {
  it("calls the API under /api/v1 and returns the JSON body", async () => {
    const fetchMock = respond(200, { status: "ok" });
    vi.stubGlobal("fetch", fetchMock);
    await expect(api<{ status: string }>("/ping")).resolves.toEqual({ status: "ok" });
    expect(fetchMock.mock.calls[0]?.[0]).toBe("/api/v1/ping");
  });

  it("sends JSON bodies with a JSON content type", async () => {
    const fetchMock = respond(201, { id: 1 });
    vi.stubGlobal("fetch", fetchMock);
    await api("/brands", { method: "POST", body: JSON.stringify({ name: "x" }) });
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(new Headers(init.headers).get("Content-Type")).toBe("application/json");
  });

  it("returns undefined for 204 No Content", async () => {
    vi.stubGlobal("fetch", respond(204, null));
    await expect(api("/auth/logout", { method: "POST" })).resolves.toBeUndefined();
  });

  it("[UT-WEB-002] turns the standard error body into an ApiError with the request id", async () => {
    vi.stubGlobal(
      "fetch",
      respond(401, { error: { message: "Not signed in.", code: "unauthorized", request_id: "abc-12345" } }),
    );
    const error = await api("/users/me").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 401,
      code: "unauthorized",
      requestId: "abc-12345",
      message: "Not signed in.",
    });
  });

  it("[UT-WEB-002] reads the message from an error detail object", async () => {
    vi.stubGlobal("fetch", respond(422, { error: { code: "not_an_image", message: "Not an image.", details: null } }));
    await expect(api("/x")).rejects.toMatchObject({ message: "Not an image." });
  });

  it("[UT-WEB-002] still gives an error when the body is not JSON", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("Bad gateway", { status: 502, headers: { "X-Request-ID": "rid-99999" } })),
    );
    await expect(api("/x")).rejects.toMatchObject({ status: 502, requestId: "rid-99999" });
  });
});
