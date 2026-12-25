import { act, cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import homeHtml from "@/legacy/home.html?raw";
import { forgetMe } from "@/lib/auth";
import { Home } from "./Home";

const [pageHtml, frameHtml] = homeHtml.split('<script type="text/plain" id="authSrc">');
const ids = (html: string) => [...html.matchAll(/data-testid="([^"]+)"/g)].map((m) => m[1]);

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise(() => {})),
  ); // never answers: the page stays signed-out
  vi.stubGlobal(
    "matchMedia",
    vi.fn(() => ({ matches: true, addEventListener() {}, removeEventListener() {} })),
  );
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.stubGlobal("scrollTo", () => {});
});
afterEach(() => {
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});

describe("Home page in React", () => {
  it("keeps every data-testid of the old page, so the browser tests still find each part", () => {
    const { container } = render(<Home />);
    const old = ids(pageHtml);
    expect(old.length).toBeGreaterThan(3);
    for (const id of old) expect(container.querySelector(`[data-testid="${id}"]`), id).not.toBeNull();
    expect(container.querySelector("#authFrame")).not.toBeNull();
  });

  it("marks the emphasised words of the headline in both languages, so both get the curved line", () => {
    for (const lang of ["en", "bn"]) {
      localStorage.setItem("adbanao-lang", lang);
      const { container, unmount } = render(<Home />);
      expect(container.querySelector(".hero .display em")?.textContent, lang).toBeTruthy();
      unmount();
    }
    localStorage.removeItem("adbanao-lang");
  });

  it("opens the sign-in screen for #signin and hides the page under it", () => {
    history.replaceState(null, "", "/#signin");
    const { container } = render(<Home />);
    expect((container.querySelector("#authView") as HTMLElement).hidden).toBe(false);
    expect((container.querySelector("main") as HTMLElement).style.display).toBe("none");
  });

  it("renders every data-testid of the old sign-in frame inside the frame", async () => {
    history.replaceState(null, "", "/#signup");
    const { container } = render(<Home />);
    const frame = container.querySelector("#authFrame") as HTMLIFrameElement;
    // jsdom does not load srcdoc pages by itself: hand React the frame's document as the browser would
    await act(async () => {
      frame.dispatchEvent(new Event("load"));
    });
    const doc = frame.contentDocument!;
    const old = ids(frameHtml).filter((id) => !id.startsWith("signup-use") && id !== "signup-keep-domain");
    expect(old.length).toBeGreaterThan(10);
    for (const id of old) expect(doc.querySelector(`[data-testid="${id}"]`), id).not.toBeNull();
    expect((doc.querySelector("#fup") as HTMLFormElement).hidden).toBe(false);
    expect((doc.querySelector("#fin") as HTMLFormElement).hidden).toBe(true);
  });

  it("sign-up waits for the emailed code: the code step shows, and only the right code finishes", async () => {
    history.replaceState(null, "", "/#signup");
    const json = (status: number, body: unknown) =>
      Promise.resolve({ status, ok: status < 400, json: () => Promise.resolve(body) });
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) => {
        calls.push(`${init?.method} ${url}`);
        if (url.endsWith("/auth/signup"))
          return json(202, {
            status: "code_sent",
            email: "mita@gmail.com",
            signup_token: "tok",
            code_minutes: 10,
            resend_after: 60,
          });
        if (url.endsWith("/auth/signup/verify")) {
          const code = JSON.parse(String(init?.body)).code;
          return code === "123456"
            ? json(201, { id: 1, email: "mita@gmail.com", role: "user" })
            : json(400, { error: { message: "That code is not right." } });
        }
        return new Promise(() => {}); // /users/me and the rest never answer
      }),
    );
    const { container } = render(<Home />);
    const frame = container.querySelector("#authFrame") as HTMLIFrameElement;
    await act(async () => {
      frame.dispatchEvent(new Event("load"));
    });
    const doc = frame.contentDocument!;
    const q = (id: string) => doc.querySelector(`[data-testid="${id}"]`) as HTMLInputElement;
    fireEvent.input(q("signup-email"), { target: { value: "mita@gmail.com" } });
    fireEvent.input(q("signup-password"), { target: { value: "blue-River-42" } });
    fireEvent.click(q("signup-terms"));
    fireEvent.click(q("signup-submit"));

    await waitFor(() => expect((doc.querySelector("#fcode") as HTMLFormElement).hidden).toBe(false));
    expect((doc.querySelector("#fup") as HTMLFormElement).hidden).toBe(true);
    expect(q("signup-code-intro").textContent).toContain("mita@gmail.com");
    expect((doc.querySelector("#done") as HTMLElement).hidden).toBe(true); // not signed in yet

    fireEvent.input(q("signup-code"), { target: { value: "000000" } });
    fireEvent.click(q("signup-code-submit"));
    await waitFor(() => expect(q("signup-code-error").textContent).toBe("That code is not right."));
    expect((doc.querySelector("#done") as HTMLElement).hidden).toBe(true);

    fireEvent.input(q("signup-code"), { target: { value: "123456" } });
    fireEvent.click(q("signup-code-submit"));
    await waitFor(() => expect((doc.querySelector("#done") as HTMLElement).hidden).toBe(false));
    expect(calls.some((c) => c.endsWith("/auth/signup/verify"))).toBe(true);
  });

  it("[UT-WEB-003] shows the notification bell in the top bar only when signed in", async () => {
    const answer = (url: string) =>
      Promise.resolve(
        new Response(
          url.includes("/notifications")
            ? JSON.stringify({ items: [], unread: 0 })
            : JSON.stringify({ id: 1, email: "a@b.co", display_name: "Ann", role: "user" }),
          { status: 200 },
        ),
      );
    const { container } = render(<Home />);
    expect(container.querySelector("[data-testid=bell]")).toBeNull(); // signed out: no bell
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => answer(String(url))),
    );
    cleanup();
    forgetMe(); // the first page is still waiting for its answer
    const signed = render(<Home />);
    await waitFor(() => expect(signed.container.querySelector("[data-testid=bell]")).not.toBeNull());
  });
});
