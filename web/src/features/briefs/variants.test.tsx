/** Three ads for a brief: asking for them, their reasons, and picking one (P5-15). */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { Variants } from "./routes/Variants";

const BRIEF = { id: 3, product_id: 7, product_name: "Mustard oil", goal: "offer", is_archived: false };
const variant = (number: number, changes: object = {}) => ({
  number,
  headline: `Headline ${String(number)}`,
  reasons: {
    layout: `Layout ${String(number)}`,
    palette: "Warm colours",
    fonts: "Easy to read",
    background: "A calm kitchen",
  },
  background_source: "library",
  image_url: `/api/v1/designs/9/variants/${String(number)}/image`,
  ad_id: null,
  ...changes,
});
const DESIGN = {
  id: 9,
  brief_id: 3,
  source: "gemini",
  strategy: { angle: "Taste of home", message: "Pure oil" },
  expires_at: "2026-12-02T10:00:00Z",
  variants: [variant(1), variant(2), variant(3)],
};
const START: Record<string, Answer[]> = {
  "GET /briefs/3": [[200, BRIEF]],
  "GET /briefs/3/variants": [[200, null]],
  "POST /briefs/3/variants": [[202, { job_id: 5, status: "queued" }]],
  "GET /jobs/5": [[200, { id: 5, status: "succeeded", result: { design_id: 9 }, error: null }]],
};
const open = (id = "3") => renderPage(Variants, `/briefs/${id}`, "/briefs/$briefId");
const make = async () => {
  await userEvent.click(await screen.findByTestId("make-variants"));
};

beforeEach(() => {
  queryClient.clear();
  setLang("en");
});

describe("the ads for a brief", () => {
  it("makes three in one job and shows each with its reasons", async () => {
    const calls = fakeApi({
      ...START,
      "GET /briefs/3/variants": [
        [200, null],
        [200, DESIGN],
      ],
    });
    await open();
    expect(await screen.findByRole("heading", { level: 1 })).toHaveTextContent("Mustard oil");
    await make();
    const cards = await screen.findAllByTestId("variant");
    expect(cards.map((card) => within(card).getByTestId("variant-headline").textContent)).toEqual([
      "Headline 1",
      "Headline 2",
      "Headline 3",
    ]);
    expect(
      within(cards[1])
        .getAllByTestId("variant-reason")
        .map((one) => one.textContent),
    ).toEqual(["Layout 2", "Warm colours", "Easy to read", "A calm kitchen"]);
    expect(screen.getByText("Taste of home")).toBeInTheDocument();
    expect(calls.filter(({ call }) => call.startsWith("POST"))).toHaveLength(1);
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("says that it is working, and why a job failed", async () => {
    let finish: (answer: Answer) => void = () => undefined;
    const job = new Promise<Answer>((resolve) => (finish = resolve));
    fakeApi({ ...START, "GET /jobs/5": [job] as never });
    await open();
    await make();
    expect(await screen.findByRole("status")).toHaveTextContent("Planning and drawing three ads");
    expect(await accessibilityProblems()).toEqual([]);
    const error = { status: 422, code: "validation_error", message: "The product has no price", details: null };
    finish([200, { id: 5, status: "failed", result: null, error }]);
    expect(await screen.findByText(/The product has no price/)).toBeInTheDocument();
    expect(screen.getByTestId("make-variants")).toBeEnabled();
  });

  it("opens the ad that a pick made, and leads back to one that was picked before", async () => {
    const picked = { ...DESIGN, variants: [variant(1, { ad_id: 40 }), variant(2), variant(3)] };
    const calls = fakeApi({
      ...START,
      "GET /briefs/3/variants": [[200, picked]],
      "POST /designs/9/variants/2/pick": [[201, { id: 41 }]],
    });
    const opened = await open();
    const [first, second] = await screen.findAllByTestId("variant");
    expect(within(first).getByRole("link")).toHaveAttribute("href", "/ads/40");
    await userEvent.click(within(second).getByTestId("variant-pick"));
    await waitFor(() => {
      expect(opened).toEqual(["/ads/41"]);
    });
    expect(calls.filter(({ call }) => call.startsWith("POST"))).toHaveLength(1);
  });

  it("says why a pick was refused and asks which suggestions are left", async () => {
    const calls = fakeApi({
      ...START,
      "GET /briefs/3/variants": [
        [200, DESIGN],
        [200, null],
      ],
      "POST /designs/9/variants/1/pick": [[404, refusal("not_found", "These suggestions are gone")]],
    });
    await open();
    await userEvent.click((await screen.findAllByTestId("variant-pick"))[0]);
    expect(await screen.findByRole("alert")).toHaveTextContent("These suggestions are gone");
    await waitFor(() => {
      expect(screen.queryAllByTestId("variant")).toHaveLength(0);
    });
    expect(calls.filter(({ call }) => call === "GET /briefs/3/variants")).toHaveLength(2);
  });

  it("names the real background when the plan had hoped for another, and says who planned", async () => {
    const reasons = { ...variant(1).reasons, background: null };
    const drawn = variant(1, { background_source: "procedural", reasons });
    fakeApi({
      ...START,
      "GET /briefs/3/variants": [[200, { ...DESIGN, source: "basic", variants: [drawn, variant(2), variant(3)] }]],
    });
    await open();
    const [first] = await screen.findAllByTestId("variant");
    expect(within(first).getAllByTestId("variant-reason")[3]).toHaveTextContent("Drawn by the app");
    expect(screen.getByText(/No AI answered/)).toBeInTheDocument();
  });

  it("has a page for a brief that is not there, and works in Bangla", async () => {
    setLang("bn");
    fakeApi({ "GET /briefs/4": [[404, refusal("not_found", "Brief not found")]], ...START });
    await open("4");
    expect(await screen.findByText("পরিকল্পনাটি পাওয়া যায়নি")).toBeInTheDocument();
  });
});
