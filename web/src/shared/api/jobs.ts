import { ApiError, client, unwrap } from "./client";
import type { components } from "./schema";

const POLL_MS = 1000;
const MAX_POLLS = 300; // about five minutes
const MAX_LOST_POLLS = 5; // in a row: a restarting server or a dropped connection
const SERVER_ERROR = 500;

/** What a finished job made. */
export type JobResult = components["schemas"]["JobResult"];

const pause = (ms: number) => new Promise<void>((done) => setTimeout(done, ms));

/**
 * Waits for work the server does outside the request (`Prefer: respond-async`).
 *
 * @returns What the job made.
 * @throws ApiError as the request itself would have; "job_slow" when the job takes longer than five minutes.
 */
export async function finishedJob(job_id: number): Promise<JobResult> {
  let lost = 0;
  for (let poll = 0; poll < MAX_POLLS; poll++) {
    if (poll > 0) await pause(POLL_MS);
    let job: components["schemas"]["JobRead"];
    try {
      job = await unwrap(client.GET("/api/v1/jobs/{job_id}", { params: { path: { job_id } } }));
      lost = 0;
    } catch (problem) {
      const mayPass = problem instanceof ApiError && (problem.status === 0 || problem.status >= SERVER_ERROR);
      if (!mayPass || ++lost >= MAX_LOST_POLLS) throw problem;
      continue;
    }
    if (job.error) {
      const { message, status, code, details, words } = job.error;
      throw new ApiError(message, status, code, null, details, words);
    }
    if (job.result) return job.result;
  }
  throw new ApiError("This takes longer than usual. Look again in a few minutes.", 504, "job_slow", null);
}
