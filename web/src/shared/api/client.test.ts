import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, client, unwrap } from "./client";

function respond(status: number, body: unknown, headers: Record<string, string> = {}) {
  return vi.fn().mockResolvedValue(new Response(body === null ? null : JSON.stringify(body), { status, headers }));
}

const sent = (fetchMock: ReturnType<typeof respond>) => fetchMock.mock.calls[0][0] as Request;

afterEach(() => vi.unstubAllGlobals());

describe("the client", () => {
  it("[UT-WEB-040] calls the API under /api/v1 and returns the JSON body", async () => {
    const fetchMock = respond(200, { status: "ok" });
    vi.stubGlobal("fetch", fetchMock);
    await expect(unwrap(client.GET("/api/v1/users/me"))).resolves.toEqual({ status: "ok" });
    expect(new URL(sent(fetchMock).url).pathname).toBe("/api/v1/users/me");
  });

  it("[UT-WEB-040] sends JSON bodies with a JSON content type", async () => {
    const fetchMock = respond(201, { id: 1 });
    vi.stubGlobal("fetch", fetchMock);
    await client.POST("/api/v1/brands", { body: { name: "x" } });
    expect(sent(fetchMock).headers.get("Content-Type")).toBe("application/json");
    await expect(sent(fetchMock).json()).resolves.toEqual({ name: "x" });
  });

  it("[UT-WEB-040] returns undefined for 204 No Content", async () => {
    vi.stubGlobal("fetch", respond(204, null));
    await expect(unwrap(client.POST("/api/v1/auth/logout"))).resolves.toBeUndefined();
  });

  it("[UT-WEB-002] turns the standard error body into an ApiError with the request id", async () => {
    vi.stubGlobal(
      "fetch",
      respond(401, { error: { message: "Not signed in.", code: "unauthorized", request_id: "abc-12345" } }),
    );
    const error = await client.GET("/api/v1/users/me").catch((e: unknown) => e);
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
    await expect(client.GET("/api/v1/users/me")).rejects.toMatchObject({ message: "Not an image." });
  });

  it("[UT-WEB-002] still gives an error when the body is not JSON", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response("Bad gateway", { status: 502, headers: { "X-Request-ID": "rid-99999" } })),
    );
    await expect(client.GET("/api/v1/users/me")).rejects.toMatchObject({ status: 502, requestId: "rid-99999" });
  });
});
