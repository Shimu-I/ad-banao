import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/legacy/pages/adsApi";
import { makePost, takeConfirmedNotice } from "@/lib/emailGate";

import { EmailGate } from "./EmailGate";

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

function fakeStorage() {
  const m = new Map<string, string>();
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, v),
    removeItem: (k: string) => void m.delete(k),
  } as unknown as Storage;
}

const codeBox = () => screen.getByTestId("email-code") as HTMLInputElement;
const confirm = () => fireEvent.click(screen.getByTestId("email-confirm"));

describe("email code box (React)", () => {
  it("shows the address, keeps only digits, sends the 6 digits and closes", async () => {
    const { calls, post } = setup([{}]);
    const onDone = vi.fn();
    render(<EmailGate email="rina@example.com" post={post} onDone={onDone} storage={fakeStorage()} />);
    expect(screen.getByTestId("email-gate").textContent).toContain("rina@example.com");
    fireEvent.change(codeBox(), { target: { value: "12a3-456789" } });
    expect(codeBox().value).toBe("123456");
    confirm();
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1));
    expect(calls).toEqual([{ path: "/auth/email/verify", body: { code: "123456" } }]);
    expect(screen.queryByTestId("email-gate")).toBeNull();
  });

  it("has the focus on the code box when it opens", () => {
    render(<EmailGate email="a@b.co" post={setup([]).post} />);
    expect(document.activeElement).toBe(codeBox());
  });

  it("does not call the server for a code that is not 6 digits", () => {
    const { calls, post } = setup([]);
    render(<EmailGate email="a@b.co" post={post} />);
    fireEvent.change(codeBox(), { target: { value: "123" } });
    confirm();
    expect(calls).toHaveLength(0);
    expect(screen.getByTestId("email-message").textContent).toContain("6 digits");
  });

  it("shows the server's reason for a wrong code and stays open", async () => {
    const { post } = setup([new ApiError(400, "That code is not right.")]);
    render(<EmailGate email="a@b.co" post={post} />);
    fireEvent.change(codeBox(), { target: { value: "000000" } });
    confirm();
    await waitFor(() => expect(screen.getByTestId("email-message").textContent).toBe("That code is not right."));
    expect(screen.getByTestId("email-message").className).toContain("bad");
    expect(screen.getByTestId("email-gate")).toBeTruthy();
  });

  it("send again asks for a new code and shows the wait message when asked too soon", async () => {
    const { calls, post } = setup([null, new ApiError(429, "Please wait 42 seconds before asking for another code.")]);
    render(<EmailGate email="a@b.co" post={post} />);
    const again = screen.getByRole("button", { name: "Send the code again" });
    fireEvent.click(again);
    await waitFor(() => expect(screen.getByTestId("email-message").textContent).toContain("new code"));
    fireEvent.click(again);
    await waitFor(() => expect(screen.getByTestId("email-message").textContent).toContain("42 seconds"));
    expect(calls.map((c) => c.path)).toEqual(["/auth/email/send", "/auth/email/send"]);
  });

  it("Sign out calls the page's sign-out", () => {
    const onSignOut = vi.fn();
    render(<EmailGate email="a@b.co" post={setup([]).post} onSignOut={onSignOut} />);
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(onSignOut).toHaveBeenCalledTimes(1);
  });

  it("sets the confirmed notice once the code is accepted, and reads it only once", async () => {
    const storage = fakeStorage();
    const onDone = vi.fn();
    render(<EmailGate email="a@b.co" post={setup([{}]).post} storage={storage} onDone={onDone} />);
    fireEvent.change(codeBox(), { target: { value: "123456" } });
    confirm();
    await waitFor(() => expect(onDone).toHaveBeenCalled());
    expect(takeConfirmedNotice(storage)).toBe(true);
    expect(takeConfirmedNotice(storage)).toBe(false);
  });

  it("does not set the notice when the code is refused", async () => {
    const storage = fakeStorage();
    render(<EmailGate email="a@b.co" post={setup([new ApiError(400, "wrong code")]).post} storage={storage} />);
    fireEvent.change(codeBox(), { target: { value: "123456" } });
    confirm();
    await waitFor(() => expect(screen.getByTestId("email-message").textContent).toBe("wrong code"));
    expect(takeConfirmedNotice(storage)).toBe(false);
  });
});

describe("makePost", () => {
  it("[UT-WEB-002] sends cookies and JSON, and turns an error reply into ApiError", async () => {
    const seen: RequestInit[] = [];
    const f = (async (_u: string, init: RequestInit) => {
      seen.push(init);
      return new Response(JSON.stringify({ error: { message: "no" } }), { status: 400 });
    }) as unknown as typeof fetch;
    const post = makePost(f, "/api/v1");
    await expect(post("/auth/email/verify", { code: "123456" })).rejects.toMatchObject({ status: 400, detail: "no" });
    expect(seen[0].credentials).toBe("include");
    expect(seen[0].body).toBe('{"code":"123456"}');
  });
});
