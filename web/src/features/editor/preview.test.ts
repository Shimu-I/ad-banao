import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createPreviewer, PREVIEW_DELAY } from "./preview";

interface Answer {
  resolve: (picture: Blob) => void;
  reject: (error: unknown) => void;
}

const picture = new Blob(["png"]);
let made = 0;

beforeEach(() => {
  vi.useFakeTimers();
  made = 0;
  URL.createObjectURL = vi.fn(() => `blob:${String(++made)}`);
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => vi.useRealTimers());

function setUp() {
  const state: { now: string | null } = { now: "first" };
  const answers: Answer[] = [];
  const draw = vi.fn<(change: string) => Promise<Blob>>(
    () => new Promise((resolve, reject) => answers.push({ resolve, reject })),
  );
  const show = vi.fn();
  const fail = vi.fn();
  const previewer = createPreviewer({ read: () => state.now, draw, show, fail });
  const change = (to: string | null) => {
    state.now = to;
    previewer.ask();
  };
  const answer = async (index: number) => {
    answers[index]?.resolve(picture);
    await vi.advanceTimersByTimeAsync(0);
  };
  return { previewer, change, answer, answers, draw, show, fail };
}

const pause = () => vi.advanceTimersByTimeAsync(PREVIEW_DELAY);

describe("the preview of the ad", () => {
  it("[UT-WEB-021] asks 300 ms after the last change, once, with the newest state", async () => {
    const { change, draw, show, answer } = setUp();
    change("a");
    await vi.advanceTimersByTimeAsync(299);
    change("ab");
    await vi.advanceTimersByTimeAsync(299);
    expect(draw).not.toHaveBeenCalled();

    await vi.advanceTimersByTimeAsync(1);
    await answer(0);

    expect(draw.mock.calls).toEqual([["ab"]]);
    expect(show.mock.calls).toEqual([["blob:1", "ab"]]);
  });

  it("[UT-WEB-021] draws one picture at a time, and then only the newest state", async () => {
    const { change, draw, show, answer } = setUp();
    change("a");
    await pause();
    for (const state of ["b", "c", "d"]) {
      change(state);
      await pause();
    }
    expect(draw).toHaveBeenCalledTimes(1);

    await answer(0);
    await answer(1);

    expect(draw.mock.calls).toEqual([["a"], ["d"]]);
    expect(show.mock.calls.map(([, state]: unknown[]) => state)).toEqual(["a", "d"]);
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:1");
  });

  it("[UT-WEB-021] does not ask again for a state that is already in the picture, or when there is no ad", async () => {
    const { change, draw, answer } = setUp();
    change("a");
    await pause();
    await answer(0);
    change("a");
    await pause();
    change(null);
    await pause();
    expect(draw).toHaveBeenCalledTimes(1);
  });

  it("[UT-WEB-021] tells the editor about a failure and tries again with the next change", async () => {
    const { change, answers, answer, draw, show, fail } = setUp();
    change("a");
    await pause();
    answers[0]?.reject(new Error("429"));
    await vi.advanceTimersByTimeAsync(0);
    expect(fail).toHaveBeenCalledTimes(1);

    change("a");
    await pause();
    await answer(1);
    expect(draw).toHaveBeenCalledTimes(2);
    expect(show).toHaveBeenCalledTimes(1);
  });

  it("[UT-WEB-021] forgets answers and changes from before it was dropped", async () => {
    const { previewer, change, answers, answer, draw, show, fail } = setUp();
    change("a");
    await pause();
    change("b");
    await pause();
    previewer.drop();
    await answer(0);
    expect(show).not.toHaveBeenCalled();
    expect(draw).toHaveBeenCalledTimes(1);

    change("c");
    await pause();
    previewer.drop();
    answers[1]?.reject(new Error("late"));
    await vi.advanceTimersByTimeAsync(0);
    expect(fail).not.toHaveBeenCalled();
  });
});
