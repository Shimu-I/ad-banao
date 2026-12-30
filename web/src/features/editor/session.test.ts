import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Ad } from "./adsApi";
import { testSpec } from "./testing/spec";
import { makeSession } from "./session";

const AUTOSAVE_PAUSE = 1600; // a little over the pause the page waits after an edit

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("saving on the create page", () => {
  it("[REG-036] does not say Saved while a newer edit is still waiting", async () => {
    const editor = makeSession(() => {}, testSpec);
    editor.s.adId = 1;
    editor.s.phase = "done";
    const answers: Array<() => void> = [];
    const update = vi.spyOn(editor.api, "updateAd").mockImplementation(
      () =>
        new Promise((resolve) => {
          answers.push(() => {
            resolve({ id: 1, updated_at: "2026-12-25T00:00:00Z", approved: false } as Ad);
          });
        }),
    );
    vi.spyOn(editor.api, "verifyAd").mockReturnValue(new Promise(() => {}));

    editor.edited();
    await vi.advanceTimersByTimeAsync(AUTOSAVE_PAUSE); // the first save is on its way
    editor.edited(); // one more edit before the server has answered
    answers[0]();
    await vi.advanceTimersByTimeAsync(0);
    expect(editor.s.saveMsg).toBe("Saving…");

    await vi.advanceTimersByTimeAsync(AUTOSAVE_PAUSE);
    answers[1]();
    await vi.advanceTimersByTimeAsync(0);
    expect(update).toHaveBeenCalledTimes(2);
    expect(editor.s.saveMsg).toBe("Saved to your account.");
  });
});

describe("leaving the create page", () => {
  it("[REG-041] draws nothing after the page is gone, whatever finishes late", async () => {
    const draw = vi.fn();
    const editor = makeSession(draw, testSpec);
    editor.s.adId = 1;
    editor.s.phase = "done";
    let answer = () => {};
    vi.spyOn(editor.api, "updateAd").mockImplementation(
      () =>
        new Promise((resolve) => {
          answer = () => {
            resolve({ id: 1, updated_at: "2026-12-25T00:00:00Z", approved: false } as Ad);
          };
        }),
    );
    const check = vi.spyOn(editor.api, "verifyAd").mockRejectedValue(new Error("offline"));
    editor.enter();
    editor.toast("Copied"); // goes away by itself after a while
    editor.edited();
    editor.leave();
    draw.mockClear();

    answer(); // the save that leaving started; its check fails, which is a message too
    await vi.advanceTimersByTimeAsync(10_000);
    expect(check).toHaveBeenCalled();
    expect(draw).not.toHaveBeenCalled();

    editor.enter(); // React may come back with the same session
    editor.toast("Copied");
    expect(draw).toHaveBeenCalled();
  });
});
