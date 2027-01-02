import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import { installTaps } from "./taps";

const skipTransition = vi.fn();
const pressed = vi.fn();

function change(active: boolean) {
  const transition = active ? { skipTransition, finished: Promise.resolve() } : null;
  Object.defineProperty(document, "activeViewTransition", { value: transition, configurable: true });
}

function button() {
  const [one, words] = [document.createElement("button"), document.createElement("span")];
  one.append(words);
  one.addEventListener("click", pressed);
  document.body.replaceChildren(one);
  document.elementFromPoint = vi.fn(() => words);
  return one;
}

const tap = async (target: Element) => {
  target.dispatchEvent(new MouseEvent("click", { bubbles: true, clientX: 5, clientY: 7 }));
  await Promise.resolve();
};

describe("a tap while a page change is animated", () => {
  beforeAll(installTaps);
  afterEach(() => {
    vi.clearAllMocks();
  });

  it("ends the animation and reaches what lies under it, once", async () => {
    change(true);
    const under = button();

    await tap(document.documentElement);

    expect(skipTransition).toHaveBeenCalledOnce();
    expect(document.elementFromPoint).toHaveBeenCalledWith(5, 7);
    expect(pressed).toHaveBeenCalledOnce();
    expect(under).toHaveFocus();
  });

  it("leaves every other tap alone", async () => {
    const under = button();
    change(false);
    await tap(document.documentElement);
    expect(pressed).not.toHaveBeenCalled();

    change(true);
    await tap(under);
    expect(pressed).toHaveBeenCalledOnce();
    expect(skipTransition).not.toHaveBeenCalled();
  });

  it("does nothing where there is nothing to press", async () => {
    change(true);
    button();
    document.elementFromPoint = vi.fn(() => null);

    await tap(document.documentElement);

    expect(pressed).not.toHaveBeenCalled();
  });
});
