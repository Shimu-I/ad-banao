import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, client, unwrap } from "./client";

const fetchMock = vi.fn<(request: Request) => Promise<Response>>();

function answer(status: number, body: string | null, headers: Record<string, string> = {}): void {
  fetchMock.mockResolvedValue(new Response(body, { status, headers }));
}

const sent = (): Request => fetchMock.mock.calls[0][0];

describe("the typed client", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", fetchMock);
    document.cookie = "csrf_token=token-1";
  });
  afterEach(() => {
    document.cookie = "csrf_token=; max-age=0";
    fetchMock.mockReset();
    vi.unstubAllGlobals();
  });

  it("[UT-WEB-002] turns a 422 envelope into an ApiError with code, message and request id", async () => {
    const details = [{ loc: ["body", "display_name"], msg: "Too long" }];
    answer(
      422,
      JSON.stringify({
        error: { code: "validation_error", message: "Check the form.", details, request_id: "abc-12345" },
      }),
    );
    const error: unknown = await client.PATCH("/api/v1/users/me", { body: {} }).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 422,
      code: "validation_error",
      message: "Check the form.",
      requestId: "abc-12345",
      details,
    });
  });

  it("[UT-WEB-002] still gives an ApiError when the answer is not the API's", async () => {
    answer(502, "Bad gateway", { "X-Request-ID": "rid-99999" });
    await expect(client.GET("/api/v1/users/me")).rejects.toMatchObject({
      name: "ApiError",
      status: 502,
      code: "error",
      requestId: "rid-99999",
    });
  });

  it("[UT-WEB-002] gives an ApiError with status 0 when the server cannot be reached", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(client.GET("/api/v1/users/me")).rejects.toMatchObject({
      name: "ApiError",
      status: 0,
      code: "network_error",
      requestId: null,
    });
  });

  it("[SEC-CSRF-001] sends the CSRF token with a change and not with a read", async () => {
    answer(200, "{}");
    await client.PATCH("/api/v1/users/me", { body: {} });
    expect(sent().headers.get("X-CSRF-Token")).toBe("token-1");

    fetchMock.mockClear();
    answer(200, "{}");
    await client.GET("/api/v1/users/me");
    expect(sent().headers.has("X-CSRF-Token")).toBe(false);
  });

  it("[UT-WEB-002] unwrap gives the body of a good answer and passes a refusal on", async () => {
    answer(200, JSON.stringify({ id: 7 }));
    await expect(unwrap(client.GET("/api/v1/users/me"))).resolves.toEqual({ id: 7 });
    expect(new URL(sent().url).pathname).toBe("/api/v1/users/me");

    answer(401, JSON.stringify({ error: { code: "unauthorized", message: "Not signed in.", request_id: "r-1" } }));
    await expect(unwrap(client.GET("/api/v1/users/me"))).rejects.toMatchObject({ status: 401, code: "unauthorized" });
  });
});
