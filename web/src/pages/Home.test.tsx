import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import homeHtml from "@/legacy/home.html?raw";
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
});
