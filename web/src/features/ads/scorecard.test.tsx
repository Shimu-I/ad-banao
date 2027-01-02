import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { AdDetails } from "./routes/AdDetails";
import { AD, APPROVED, OIL, page, PASSED, version } from "./testing/records";

const result = (module: string, rule: string, more: object = {}) => ({
  ...PASSED.checks[0],
  module,
  rule,
  message: `${rule} in English`,
  ...more,
});
const problem = (module: string, rule: string, more: object = {}) =>
  result(module, rule, { result: "issue_found", fixable: true, suggestion: `Change ${rule}.`, ...more });

const FAINT = problem("quality", "text_contrast");
const SMALL = problem("quality", "text_size", { blocking: false });
const OLD_PHOTO = problem("integrity", "photo_unchanged", { fixable: false });
const FINE = [result("price", "price_matches"), result("quality", "safe_zone", { blocking: false })];
const run = (outcome: string, ...checks: object[]) => ({ ...PASSED, result: outcome, checks });

/** The page of ad 5 with this check, and what the server answers to Fix. */
async function openAd(found: object, fixed: Answer[] = [], ad = AD) {
  const calls = fakeApi({
    "GET /ads/5": [[200, ad]],
    "POST /ads/5/verify": [[200, found]],
    "GET /ads/5/versions": [page([version(1, { current: true })])],
    "GET /products": [page([OIL])],
    "GET /brands": [page([{ id: 1, name: "Shonar Gram", is_archived: false }])],
    "POST /ads/5/fix": fixed,
  });
  await renderPage(AdDetails, "/ads/5", "/ads/$adId");
  await screen.findByTestId("check-result");
  return calls;
}
const groups = () =>
  within(screen.getByTestId("checks"))
    .getAllByRole("heading", { level: 3 })
    .map((heading) => heading.textContent);
const row = (rule: string) => screen.getByText(`${rule} in English`).closest("li") as HTMLElement;
const sent = (calls: { call: string; body: unknown }[]) =>
  calls.filter(({ call }) => call === "POST /ads/5/fix").map(({ body }) => body);

beforeEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
  setLang("en");
});

describe("the scorecard", () => {
  it("groups the results, with what stops the ad first and what passed last", async () => {
    await openAd(run("issue_found", ...FINE, SMALL, OLD_PHOTO));
    expect(groups()).toEqual(["Photo", "Readability", "Price"]);
    expect(row("photo_unchanged")).toHaveAttribute("data-level", "stop");
    expect(row("text_size")).toHaveAttribute("data-level", "advice");
    const passed = screen.getByText("All words are where the platform does not cover them.").closest("li");
    expect(passed).toHaveAttribute("data-level", "passed");
    expect(row("photo_unchanged")).toHaveTextContent("Photo: Issue found");
    expect(row("text_size")).toHaveTextContent("Readability: Advice");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("does not call a result it does not know passed", async () => {
    await openAd(run("issue_found", result("price", "price_matches", { result: "?" })));
    expect(row("price_matches")).toHaveAttribute("data-level", "stop");
    expect(row("price_matches")).toHaveTextContent("Price: Cannot verify");
  });

  it("keeps Approve closed while something red is left, and open for advice", async () => {
    await openAd(run("issue_found", FAINT));
    expect(screen.getByTestId("approve")).toBeDisabled();
  });

  it("says that only advice is left instead of that all passed", async () => {
    await openAd(run("verified", ...FINE, SMALL));
    expect(screen.getByTestId("check-result")).toHaveTextContent("Nothing stops this ad. There is advice below.");
    expect(screen.getByTestId("approval-hint")).toHaveTextContent("advice");
    expect(screen.getByTestId("approve")).toBeEnabled();
  });
});

describe("Fix", () => {
  const REPAIRED = {
    ad: { ...AD, status: "verified", headline: "New words" },
    verification: run("verified", ...FINE, result("quality", "text_contrast")),
    fixed: [{ ...FAINT, fixed_by: "rules" }],
  };

  it("is offered only where the server can repair the problem", async () => {
    await openAd(run("issue_found", ...FINE, FAINT, OLD_PHOTO));
    expect(within(row("text_contrast")).getByRole("button", { name: "Fix: Readability" })).toBeEnabled();
    expect(within(row("photo_unchanged")).queryByRole("button")).toBeNull();
    expect(screen.queryByTestId("fix-all")).toBeNull(); // one button is enough for one problem
  });

  it("repairs one problem, shows the new version and its check, and lets the person approve", async () => {
    const calls = await openAd(run("issue_found", ...FINE, FAINT), [[200, REPAIRED]]);
    await userEvent.click(screen.getByTestId("fix"));
    expect(await screen.findByText(/Fixed. This is a new version/)).toBeInTheDocument();
    expect(sent(calls)).toEqual([{ rules: ["text_contrast"] }]);
    expect(screen.getByText("The words stand out from what is behind them.")).toBeInTheDocument();
    expect(screen.queryByTestId("fix")).toBeNull();
    expect(screen.getByRole("heading", { name: "Checks" })).toHaveFocus(); // the button is gone
    await waitFor(() => {
      expect(screen.getByTestId("approve")).toBeEnabled();
    });
    expect(calls.filter(({ call }) => call === "POST /ads/5/verify")).toHaveLength(1); // the repair checked it
  });

  it("repairs everything at once", async () => {
    const calls = await openAd(run("issue_found", FAINT, SMALL, OLD_PHOTO), [[200, REPAIRED]]);
    await userEvent.click(screen.getByTestId("fix-all"));
    await screen.findByText(/Fixed. This is a new version/);
    expect(sent(calls)).toEqual([{ rules: ["text_contrast", "text_size"] }]);
  });

  it("says when the problem could not be repaired", async () => {
    const found = run("issue_found", FAINT);
    await openAd(found, [[200, { ad: AD, verification: found, fixed: [] }]]);
    await userEvent.click(screen.getByTestId("fix"));
    expect(await screen.findByText(/could not be fixed automatically/)).toBeInTheDocument();
    expect(screen.getByTestId("fix")).toBeEnabled();
  });

  it("says when only a part was repaired", async () => {
    const left = { ...REPAIRED, verification: run("verified", SMALL) };
    await openAd(run("issue_found", FAINT, SMALL), [[200, left]]);
    await userEvent.click(screen.getByTestId("fix-all"));
    expect(await screen.findByText(/A part is fixed/)).toBeInTheDocument();
  });

  it("gives the server's reason when it refuses, and checks the ad again", async () => {
    const calls = await openAd(run("issue_found", FAINT), [[409, refusal("conflict", "This ad was changed.")]]);
    await userEvent.click(screen.getByTestId("fix"));
    expect(await screen.findByText("This ad was changed.")).toBeInTheDocument();
    await waitFor(() => {
      expect(calls.filter(({ call }) => call === "POST /ads/5/verify")).toHaveLength(2);
    });
  });

  it("warns that an approved ad needs a new approval afterwards", async () => {
    await openAd(run("verified", SMALL), [], APPROVED);
    expect(screen.getByText(/has to be approved again/)).toBeInTheDocument();
  });

  it("locks the buttons while it works, so that nobody approves the old version", async () => {
    await openAd(run("verified", SMALL, problem("brand", "logo_matches", { blocking: false })), [
      new Promise<Answer>(() => undefined) as never,
    ]);
    await userEvent.click(screen.getByTestId("fix-all"));
    await waitFor(() => {
      expect(screen.getByTestId("approve")).toBeDisabled();
    });
    for (const button of screen.getAllByTestId("fix")) expect(button).toBeDisabled();
    expect(screen.getByTestId("check-again")).toBeDisabled();
  });

  it("speaks Bangla", async () => {
    setLang("bn");
    await openAd(run("issue_found", FAINT), [[200, REPAIRED]]);
    expect(row("text_contrast")).toHaveTextContent("পড়ার সুবিধা: সমস্যা");
    await userEvent.click(screen.getByTestId("fix"));
    expect(await screen.findByText(/ঠিক হয়েছে/)).toBeInTheDocument();
  });
});
