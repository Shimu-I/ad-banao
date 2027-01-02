import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import type { Check, Verification } from "./api";
import { AdDetails } from "./routes/AdDetails";
import { AD, OIL, page, PASSED, version } from "./testing/records";

const ASKABLE: Verification = { ...PASSED, can_ask_ai: true };
const judged = (criterion: string, low: boolean, score: number): Check => ({
  module: "opinion",
  rule: "ai_opinion",
  result: low ? "issue_found" : "verified",
  severity: low ? "suggestion" : null,
  message: "English message.",
  suggestion: low ? "English advice." : null,
  evidence: null,
  blocking: false,
  fixable: false,
  code: `${criterion}_${low ? "low" : "ok"}`,
  values: { score, note_en: "Four texts stand close together.", note_bn: "চারটি লেখা খুব কাছাকাছি।" },
});
const JUDGED: Verification = {
  ...PASSED,
  can_ask_ai: false,
  checks: [...PASSED.checks, judged("focal_point", false, 4), judged("clutter", true, 2)],
};
const ACCEPTED: Answer = [202, { job_id: 8, status: "queued" }];
const DONE: Answer = [200, { id: 8, status: "succeeded", result: { ad_id: 5 }, error: null }];

/** The page of ad 5, which shows version 3. */
async function openAd(check: Verification, answers: Record<string, Answer[]> = {}) {
  const calls = fakeApi({
    "GET /ads/5": [[200, AD]],
    "POST /ads/5/verify": [[200, check]],
    "GET /ads/5/versions": [page([version(3, { current: true })])],
    "GET /products": [page([OIL])],
    "GET /brands": [page([{ id: 1, name: "Shonar Gram", is_archived: false }])],
    "POST /ads/5/versions/3/opinion": [ACCEPTED],
    "GET /jobs/8": [DONE],
    "GET /ads/5/verification": [[200, JUDGED]],
    ...answers,
  });
  await renderPage(AdDetails, "/ads/5", "/ads/$adId");
  await screen.findByTestId("check-result");
  return calls;
}
const press = async () => userEvent.click(await screen.findByTestId("ask-opinion"));

beforeEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
  setLang("en");
});

describe("asking an AI for its opinion", () => {
  it("says that the picture is sent, asks only after the press, and shows the advice", async () => {
    const calls = await openAd(ASKABLE);
    expect(screen.getByText(/sends a small copy of the picture/)).toBeInTheDocument();
    expect(calls.some(({ call }) => call.includes("opinion"))).toBe(false);
    await press();
    expect(await screen.findByText(/finds the ad crowded \(2 of 5\)\. Four texts/)).toBeInTheDocument();
    expect(screen.getByText(/Take away a text/)).toBeInTheDocument();
    expect(screen.getByTestId("check-result")).toHaveAttribute("data-result", "verified");
    expect(screen.getByTestId("approve")).toBeEnabled();
    expect(screen.queryByTestId("ask-opinion")).toBeNull();
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("is not offered when no AI can be asked", async () => {
    await openAd(PASSED);
    expect(screen.queryByTestId("ask-opinion")).toBeNull();
  });

  it("says so when the free limit is used up, and can be tried again", async () => {
    const error = { ...refusal("unavailable", "The AI could not look at the ad right now."), status: 503 };
    const failed: Answer = [200, { id: 8, status: "failed", result: null, error }];
    await openAd(ASKABLE, { "GET /jobs/8": [failed, DONE] });
    await press();
    await waitFor(() => {
      expect(screen.getByTestId("ask-opinion")).toBeEnabled();
    });
    expect(screen.queryByText(/finds the ad crowded/)).toBeNull();
    await press();
    expect(await screen.findByText(/finds the ad crowded/)).toBeInTheDocument();
  });

  it("is in Bangla on the Bangla page, with the Bangla note", async () => {
    setLang("bn");
    await openAd(JUDGED);
    const checks = await screen.findByTestId("checks");
    expect(checks).toHaveTextContent("চারটি লেখা খুব কাছাকাছি।");
    expect(checks).toHaveTextContent("৫-এ ২");
    expect(checks).not.toHaveTextContent("Four texts");
  });
});
