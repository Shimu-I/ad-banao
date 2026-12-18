import { describe, expect, it } from "vitest";

import { ApiError } from "./adsApi";
import { makePost, showEmailGate, takeConfirmedNotice } from "./emailGate";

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

const tick = () => new Promise((r) => setTimeout(r, 0));
const press = async (b: HTMLElement) => {
  b.click();
  await tick();
};
const q = <T extends Element>(root: ParentNode, sel: string) => root.querySelector(sel) as T;

describe("email code box", () => {
  it("shows the address, keeps only digits, and sends the 6 digits", async () => {
    const { calls, post } = setup([{}]);
    let done = 0;
    const box = showEmailGate({ email: "rina@example.com" }, { post, onDone: () => done++ });
    expect(box.textContent).toContain("rina@example.com");
    const input = q<HTMLInputElement>(box, "input");
    input.value = "12a3-456789";
    input.dispatchEvent(new Event("input"));
    expect(input.value).toBe("123456");
    await press(q<HTMLButtonElement>(box, ".eg-go"));
    expect(calls).toEqual([{ path: "/auth/email/verify", body: { code: "123456" } }]);
    expect(done).toBe(1);
    expect(document.body.contains(box)).toBe(false);
  });

  it("does not call the server for a code that is not 6 digits", async () => {
    const { calls, post } = setup([]);
    const box = showEmailGate({ email: "a@b.co" }, { post });
    q<HTMLInputElement>(box, "input").value = "123";
    await press(q<HTMLButtonElement>(box, ".eg-go"));
    expect(calls).toHaveLength(0);
    expect(q(box, ".eg-msg").textContent).toContain("6 digits");
    box.remove();
  });

  it("shows the server's reason for a wrong code and stays open", async () => {
    const { post } = setup([new ApiError(400, "That code is not right.")]);
    const box = showEmailGate({ email: "a@b.co" }, { post });
    q<HTMLInputElement>(box, "input").value = "000000";
    await press(q<HTMLButtonElement>(box, ".eg-go"));
    expect(q(box, ".eg-msg").textContent).toBe("That code is not right.");
    expect(document.body.contains(box)).toBe(true);
    box.remove();
  });

  it("send again asks for a new code and shows the wait message when asked too soon", async () => {
    const { calls, post } = setup([null, new ApiError(429, "Please wait 42 seconds before asking for another code.")]);
    const box = showEmailGate({ email: "a@b.co" }, { post });
    const again = box.querySelectorAll<HTMLButtonElement>(".eg-row button")[0];
    await press(again);
    expect(q(box, ".eg-msg").textContent).toContain("new code");
    await press(again);
    expect(q(box, ".eg-msg").textContent).toContain("42 seconds");
    expect(calls.map((c) => c.path)).toEqual(["/auth/email/send", "/auth/email/send"]);
    box.remove();
  });
});

describe("makePost", () => {
  it("[UT-WEB-002] sends cookies and JSON, and turns an error reply into ApiError", async () => {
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

describe("confirmed notice", () => {
  it("is set once the code is accepted and read only once", async () => {
    const { post } = setup([{}]);
    const storage = new Map<string, string>();
    const fake = {
      getItem: (k: string) => storage.get(k) ?? null,
      setItem: (k: string, v: string) => void storage.set(k, v),
      removeItem: (k: string) => void storage.delete(k),
    } as unknown as Storage;
    const box = showEmailGate({ email: "rina@example.com" }, { post, storage: fake });
    const input = q<HTMLInputElement>(box, '[data-testid="email-code"]');
    input.value = "123456";
    await press(q<HTMLElement>(box, '[data-testid="email-confirm"]'));
    expect(takeConfirmedNotice(fake)).toBe(true);
    expect(takeConfirmedNotice(fake)).toBe(false);
  });

  it("is not set when the code is refused", async () => {
    const { post } = setup([new ApiError(400, "wrong code")]);
    const storage = new Map<string, string>();
    const fake = {
      getItem: (k: string) => storage.get(k) ?? null,
      setItem: (k: string, v: string) => void storage.set(k, v),
      removeItem: (k: string) => void storage.delete(k),
    } as unknown as Storage;
    const box = showEmailGate({ email: "rina@example.com" }, { post, storage: fake });
    q<HTMLInputElement>(box, '[data-testid="email-code"]').value = "123456";
    await press(q<HTMLElement>(box, '[data-testid="email-confirm"]'));
    expect(takeConfirmedNotice(fake)).toBe(false);
  });
});
