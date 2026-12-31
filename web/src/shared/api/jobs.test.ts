import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type Answer, fakeApi, refusal } from "@/shared/testing/renderPage";

import { finishedJob } from "./jobs";

const JOB = "GET /jobs/5";
const DONE: Answer = [200, { status: "succeeded", result: { design_id: 9 }, error: null }];
const RUNNING: Answer = [200, { status: "running", result: null, error: null }];
const DOWN: Answer = [503, refusal("http_503", "Starting")];
/** Runs the wait with a clock that jumps; the outcome is what it gave or threw. */
async function outcome(answers: Answer[]) {
  const calls = fakeApi({ [JOB]: answers });
  const waiting = finishedJob(5).catch((error: unknown) => error);
  await vi.runAllTimersAsync();
  return { got: await waiting, polls: calls.length };
}

beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
});

describe("waiting for a job", () => {
  it("asks until it is finished, also over a short failure of the server", async () => {
    expect(await outcome([RUNNING, DOWN, RUNNING, DONE])).toEqual({ got: { design_id: 9 }, polls: 4 });
  });

  it("throws at once what the job failed with, also when that is a server error", async () => {
    const error = { status: 502, code: "http_502", message: "No answer", details: null };
    const { got, polls } = await outcome([[200, { status: "failed", result: null, error }]]);
    expect(got).toMatchObject({ status: 502, message: "No answer" });
    expect(polls).toBe(1);
  });

  it("gives up when the job is not there, the server stays away or it takes too long", async () => {
    expect(await outcome([[404, refusal("not_found", "Job not found")]])).toMatchObject({ polls: 1 });
    expect(await outcome([DOWN])).toMatchObject({ got: { status: 503 }, polls: 5 });
    expect(await outcome([RUNNING])).toMatchObject({ got: { code: "job_slow" }, polls: 300 });
  });
});
