import { describe, expect, it } from "vitest";

import { ApiError } from "./adsApi";
import { makePost, showEmailGate } from "./emailGate";

function setup(replies: Array<unknown | ApiError>) {
  const calls: Array<{ path: string; body?: unknown }> = [];
  const post = async (path: string, body?: unknown) => {
    calls.push({ path, body });
    const next = replies.shift();
    if (next instanceof ApiError) throw next;
    return next ?? null;
  };
  return { calls, post };
}

const q = <T extends Element>(root: ParentNode, sel: string) => root.querySelector(sel) as T;

describe("email code box", () => {
  it("shows the address, keeps only digits, and sends the 6 digits", async () => {
    const { calls, post } = setup([{}]);
    let done = 0;
    const box = showEmailGate({ email: "rina@example.com" }, { post, onDone: () => done++ });
    expect(box.textContent).toContain("rina@example.com");
    const input = q<HTMLInputElement>(box, "input");
    input.value = "12a3-456789";
    input.oninput?.(new Event("input"));
    expect(input.value).toBe("123456");
    await q<HTMLButtonElement>(box, ".eg-go").onclick?.(new MouseEvent("click"));
    expect(calls).toEqual([{ path: "/auth/email/verify", body: { code: "123456" } }]);
    expect(done).toBe(1);
    expect(document.body.contains(box)).toBe(false);
  });

  it("does not call the server for a code that is not 6 digits", async () => {
    const { calls, post } = setup([]);
    const box = showEmailGate({ email: "a@b.co" }, { post });
    q<HTMLInputElement>(box, "input").value = "123";
    await q<HTMLButtonElement>(box, ".eg-go").onclick?.(new MouseEvent("click"));
    expect(calls).toHaveLength(0);
    expect(q(box, ".eg-msg").textContent).toContain("6 digits");
    box.remove();
  });

  it("shows the server's reason for a wrong code and stays open", async () => {
    const { post } = setup([new ApiError(400, "That code is not right.")]);
    const box = showEmailGate({ email: "a@b.co" }, { post });
    q<HTMLInputElement>(box, "input").value = "000000";
    await q<HTMLButtonElement>(box, ".eg-go").onclick?.(new MouseEvent("click"));
    expect(q(box, ".eg-msg").textContent).toBe("That code is not right.");
    expect(document.body.contains(box)).toBe(true);
    box.remove();
  });

  it("send again asks for a new code and shows the wait message when asked too soon", async () => {
    const { calls, post } = setup([null, new ApiError(429, "Please wait 42 seconds before asking for another code.")]);
    const box = showEmailGate({ email: "a@b.co" }, { post });
    const again = box.querySelectorAll<HTMLButtonElement>(".eg-row button")[0];
    await again.onclick?.(new MouseEvent("click"));
    expect(q(box, ".eg-msg").textContent).toContain("new code");
    await again.onclick?.(new MouseEvent("click"));
    expect(q(box, ".eg-msg").textContent).toContain("42 seconds");
    expect(calls.map((c) => c.path)).toEqual(["/auth/email/send", "/auth/email/send"]);
    box.remove();
  });
});

describe("makePost", () => {
  it("sends cookies and JSON, and turns an error reply into ApiError", async () => {
    const seen: RequestInit[] = [];
    const f = (async (_u: string, init: RequestInit) => {
      seen.push(init);
      return new Response(JSON.stringify({ detail: "no" }), { status: 400 });
    }) as unknown as typeof fetch;
    const post = makePost(f, "/api/v1");
    await expect(post("/auth/email/verify", { code: "123456" })).rejects.toMatchObject({ status: 400, detail: "no" });
    expect(seen[0].credentials).toBe("include");
    expect(seen[0].body).toBe('{"code":"123456"}');
  });
});
