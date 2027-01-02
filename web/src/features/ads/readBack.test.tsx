import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { AdDetails } from "./routes/AdDetails";
import { AD, OIL, page, PASSED, version } from "./testing/records";

const reader = vi.hoisted(() => ({ can: true, fails: false }));
vi.mock("./readPicture", () => ({
  canRead: () => reader.can,
  readPicture: (_picture: Blob, places: { piece: string }[], say: (text: string) => void) => {
    say("Reading 1 of 1…");
    return reader.fails
      ? Promise.reject(new Error("broke"))
      : Promise.resolve(places.map(({ piece }) => ({ piece, text: "seen" })));
  },
}));

const WORDS = {
  version_no: 3,
  words: [{ piece: "headline", languages: ["en"], left: 1, top: 2, width: 30, height: 9 }],
};
const reading = (result: string, message: string, suggestion: string | null = null) => ({
  ...PASSED,
  checks: [
    ...PASSED.checks,
    {
      module: "ocr",
      rule: "words_read_back",
      result,
      severity: null,
      message,
      suggestion,
      evidence: null,
      code: null,
      values: null,
    },
  ],
  not_checked: [],
});

/** The page of ad 5; `judged` is what the server makes of the reading. */
async function openAd(judged: Answer, answers: Record<string, Answer[]> = {}) {
  const calls = fakeApi({
    "GET /ads/5": [[200, AD]],
    "POST /ads/5/verify": [[200, PASSED]],
    "GET /ads/5/versions": [page([version(3, { current: true })])],
    "GET /products": [page([OIL])],
    "GET /brands": [page([{ id: 1, name: "Shonar Gram", is_archived: false }])],
    "GET /ads/5/words": [[200, WORDS]],
    "GET /ads/5/versions/3/image": [[200, "png"]],
    "POST /ads/5/versions/3/findings": [judged],
    ...answers,
  });
  await renderPage(AdDetails, "/ads/5", "/ads/$adId");
  await screen.findByTestId("check-result");
  return calls;
}
const press = async () => userEvent.click(await screen.findByTestId("read-back"));

beforeEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
  setLang("en");
  Object.assign(reader, { can: true, fails: false });
});

describe("reading the words back", () => {
  it("says what it costs, and sends only what was read", async () => {
    const calls = await openAd([200, reading("verified", "fine")]);
    expect(screen.getByText(/downloads a few MB/)).toBeInTheDocument();
    expect(calls.some(({ call }) => call.includes("words"))).toBe(false); // nothing happens before the button
    await press();
    expect(await screen.findByText("The words could be read back from the finished picture.")).toBeInTheDocument();
    expect(screen.getByTestId("checks")).toHaveTextContent("Words in the picture: Verified");
    const sent = calls.find(({ call }) => call === "POST /ads/5/versions/3/findings");
    expect(sent?.body).toEqual({ words: [{ piece: "headline", text: "seen" }] });
    expect(screen.queryByTestId("read-back")).toBeNull(); // the picture of a version never changes
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("shows the advice and still lets the seller approve", async () => {
    await openAd([
      200,
      reading("issue_found", "Not read back as they were written: headline.", "Look at these words."),
    ]);
    await press();
    expect(await screen.findByText("Look at these words.")).toBeInTheDocument();
    expect(screen.getByTestId("check-result")).toHaveAttribute("data-result", "verified");
    expect(screen.getByTestId("approve")).toBeEnabled();
  });

  it("says so when the reader fails, and can try again", async () => {
    reader.fails = true;
    await openAd([200, reading("verified", "fine")]);
    await press();
    expect(await screen.findByText(/could not read the picture/)).toBeInTheDocument();
    reader.fails = false;
    await press();
    await waitFor(() => {
      expect(screen.queryByTestId("read-back")).toBeNull();
    });
  });

  it("gives the server's reason when it refuses the reading", async () => {
    await openAd([409, refusal("conflict", "The ad was changed meanwhile. Read its new picture.")]);
    await press();
    expect(await screen.findByText(/changed meanwhile/)).toBeInTheDocument();
  });

  it("is not offered by a browser that cannot do it", async () => {
    reader.can = false;
    await openAd([200, PASSED]);
    expect(screen.queryByTestId("read-back")).toBeNull();
  });

  it("names the check in Bangla", async () => {
    setLang("bn");
    await openAd([200, reading("verified", "fine")]);
    await press();
    expect(await screen.findByText("তৈরি ছবি থেকে লেখাগুলো পড়া গেছে।")).toBeInTheDocument();
  });
});
