import { afterEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";

import { knownUser, startSession, takeEndedReason, type User } from "./session";
import { withSessionWatch } from "./watchSession";

const USER = { id: 1, email: "rina@example.com" } as User;
const SUSPENDED = JSON.stringify({ error: { code: "forbidden", message: "This account has been suspended." } });

async function call(path: string, status: number, body = "{}") {
  const onEnded = vi.fn();
  const response = await withSessionWatch(() => Promise.resolve(new Response(body, { status })), onEnded)(path);
  return { onEnded, response };
}

afterEach(() => {
  queryClient.clear();
  takeEndedReason();
});

describe("a session that ends while a page is open", () => {
  it("[UT-WEB-016] is ended here too, once, and all that belonged to the person is forgotten", async () => {
    startSession(USER);
    queryClient.setQueryData(["brands", "list", {}], ["Rongdhonu"]);
    const first = await call("/api/v1/ads", 401);
    const second = await call("/api/v1/brands", 401);
    expect(first.onEnded).toHaveBeenCalledOnce();
    expect(second.onEnded).not.toHaveBeenCalled();
    expect(knownUser()).toBeNull();
    expect(queryClient.getQueryData(["brands", "list", {}])).toBeUndefined();
    expect(takeEndedReason()).toBe("expired");
    expect(takeEndedReason()).toBeUndefined();
  });

  it("[UT-WEB-016] knows a suspended account from another refusal, and leaves the answer readable", async () => {
    startSession(USER);
    expect((await call("/api/v1/admin/users", 403)).onEnded).not.toHaveBeenCalled();
    const { onEnded, response } = await call("/api/v1/ads", 403, SUSPENDED);
    expect(onEnded).toHaveBeenCalledOnce();
    expect(takeEndedReason()).toBe("suspended");
    expect(await response.text()).toBe(SUSPENDED);
  });

  it.each([
    ["a wrong password", "/api/v1/auth/login", 401],
    ["another site", "https://elsewhere.example/api/v1/ads", 401],
    ["an answer that is fine", "/api/v1/ads", 200],
  ])("[UT-WEB-016] is not ended by %s", async (_what, path, status) => {
    startSession(USER);
    expect((await call(path, status)).onEnded).not.toHaveBeenCalled();
    expect(knownUser()).toEqual(USER);
  });

  it("[UT-WEB-016] says nothing to a visitor", async () => {
    expect((await call("/api/v1/users/me", 401)).onEnded).not.toHaveBeenCalled();
  });
});
