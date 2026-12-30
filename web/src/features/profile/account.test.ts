import { afterEach, describe, expect, it, vi } from "vitest";

import { type User } from "@/features/auth";
import { queryClient } from "@/shared/api/queryClient";
import { queryKeys } from "@/shared/api/queryKeys";

import { changePassword, downloadBackup, updateProfile } from ".";

function answer(status: number, body: unknown): Request[] {
  const requests: Request[] = [];
  vi.stubGlobal("fetch", (request: Request) => {
    requests.push(request.clone());
    return Promise.resolve(new Response(status === 204 ? null : JSON.stringify(body), { status }));
  });
  return requests;
}

afterEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
});

describe("the account calls", () => {
  it("[UT-WEB-018] saves the profile and shows the new name everywhere without asking again", async () => {
    const saved = { id: 1, display_name: "Rina" } as User;
    const requests = answer(200, saved);
    await updateProfile({ display_name: "Rina" });
    expect(requests[0].method).toBe("PATCH");
    expect(await requests[0].json()).toEqual({ display_name: "Rina" });
    expect(queryClient.getQueryData(queryKeys.me)).toEqual(saved);
  });

  it("[UT-WEB-018] changes the password, and passes a refusal on", async () => {
    const requests = answer(204, null);
    await changePassword("old-River-42", "new-River-42");
    expect(await requests[0].json()).toEqual({ current_password: "old-River-42", new_password: "new-River-42" });
    answer(400, { error: { code: "bad_request", message: "Your current password is not right." } });
    await expect(changePassword("x", "new-River-42")).rejects.toThrow("Your current password is not right.");
  });

  it("[UT-WEB-018] says when the backup could not be made", async () => {
    answer(500, null);
    expect(await downloadBackup()).toBe("Could not make the backup. Please try again.");
  });
});
