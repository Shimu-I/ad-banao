import type { RegisteredRouter } from "@tanstack/react-router";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

import { installNavigation } from "./navigation";

const push = vi.fn();
const preloadRoute = vi.fn(async () => undefined);

function link(href: string): HTMLAnchorElement {
  const a = document.createElement("a");
  a.href = href;
  document.body.replaceChildren(a);
  return a;
}

describe("links between pages", () => {
  beforeAll(() => {
    installNavigation({ history: { push }, preloadRoute } as unknown as RegisteredRouter);
  });
  beforeEach(() => {
    push.mockClear();
    preloadRoute.mockClear();
  });

  it("[UT-WEB-004] a plain click hands the whole address to the router", () => {
    const click = new MouseEvent("click", { bubbles: true, cancelable: true });
    link("/next/create?ad=3#x").dispatchEvent(click);
    expect(push).toHaveBeenCalledExactlyOnceWith("/next/create?ad=3#x");
    expect(click.defaultPrevented).toBe(true);
  });

  it("[UT-WEB-004] pointing at a link fetches its page once", () => {
    const a = link("/next/terms");
    a.dispatchEvent(new Event("pointerover", { bubbles: true }));
    a.dispatchEvent(new Event("pointerover", { bubbles: true }));
    expect(preloadRoute).toHaveBeenCalledExactlyOnceWith({ to: "/terms" });
  });

  it("[UT-WEB-005] a click outside a link is left to the browser", () => {
    const click = new MouseEvent("click", { bubbles: true, cancelable: true });
    document.dispatchEvent(click);
    expect(push).not.toHaveBeenCalled();
    expect(click.defaultPrevented).toBe(false);
  });
});
