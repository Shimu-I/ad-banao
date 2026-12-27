import { cleanup, fireEvent, render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import homeHtml from "@/legacy/home.html?raw";
import { queryClient } from "@/shared/api/queryClient";
import { registerNavigator } from "@/shared/lib/nav";
import { Home } from "./Home";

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
  queryClient.clear();
  history.replaceState(null, "", "/");
});

describe("Home page in React", () => {
  it("keeps every data-testid of the old page, so the browser tests still find each part", () => {
    const { container } = render(<Home />);
    const old = ids(homeHtml);
    expect(old.length).toBeGreaterThan(3);
    for (const id of old) expect(container.querySelector(`[data-testid="${id}"]`), id).not.toBeNull();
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

  it("opens the sign-in and sign-up pages from its buttons", () => {
    const opened: string[] = [];
    registerNavigator((to) => opened.push(to));
    const { container } = render(<Home />);
    fireEvent.click(container.querySelector('[data-act="signin"]')!);
    fireEvent.click(container.querySelector('[data-act="start"]')!);
    expect(opened).toEqual(["/next/signin", "/next/signup"]);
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
    await queryClient.cancelQueries(); // the first page is still waiting for its answer
    const signed = render(<Home />);
    await waitFor(() => expect(signed.container.querySelector("[data-testid=bell]")).not.toBeNull());
  });
});
