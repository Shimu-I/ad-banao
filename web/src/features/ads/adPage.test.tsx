import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { AdDetails } from "./routes/AdDetails";
import { AD, APPROVED, OIL, page, PASSED, version, WRONG_PRICE } from "./testing/records";

type Answers = Record<string, (Answer | Promise<Answer>)[]>;

/** The page of ad 5, with these answers in place of the usual ones. */
async function openAd(answers: Answers = {}, address = "/ads/5") {
  const calls = fakeApi({
    "GET /ads/5": [[200, AD]],
    "POST /ads/5/verify": [[200, PASSED]],
    "GET /ads/5/versions": [page([version(1, { current: true })])],
    "GET /products": [page([OIL])],
    "GET /brands": [page([{ id: 1, name: "Shonar Gram", is_archived: false }])],
    "GET /ads/5/download": [[200, "png"]],
    ...answers,
  });
  await renderPage(AdDetails, address, "/ads/$adId");
  return calls;
}
const button = (name: string) => screen.findByRole("button", { name });
const count = (calls: { call: string }[], wanted: string) => calls.filter(({ call }) => call === wanted).length;
let saved: string[];
const writeText = vi.fn<(text: string) => Promise<void>>();

/** Gives this browser a share window that ends in one of these ways, in turn. */
function shareWindow(...ends: (string | null)[]) {
  const given: ShareData[] = [];
  vi.stubGlobal(
    "navigator",
    Object.assign(Object.create(navigator) as Navigator, {
      canShare: () => true,
      share: (data: ShareData) => {
        given.push(data);
        const reason = ends.shift();
        return reason ? Promise.reject(new DOMException("no", reason)) : Promise.resolve();
      },
    }),
  );
  return given;
}

beforeEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
  setLang("en");
  saved = [];
  writeText.mockReset().mockResolvedValue();
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText } });
  URL.createObjectURL = vi.fn(() => "blob:picture");
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    saved.push(this.download);
  });
});

describe("checking and approving", () => {
  it("[UT-WEB-031] checks the ad when it opens and shows each result", async () => {
    await openAd();
    expect(await screen.findByTestId("check-result")).toHaveTextContent("All checks passed.");
    const checks = within(screen.getByTestId("checks")).getAllByRole("listitem");
    expect(checks.map((check) => check.dataset.check)).toEqual(["price", "claims", "brand", "integrity"]);
    expect(checks[0]).toHaveTextContent("Price: Verified");
    expect(screen.getByText("Reading the words back is not built yet.")).toBeInTheDocument();
    await screen.findByTestId("version");
    await screen.findByTestId("post-text");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-031] says in Bangla what each readability rule found in order, and shows advice beside it", async () => {
    setLang("bn");
    const quality = (rule: string, result = "verified") => ({
      module: "quality",
      rule,
      result,
      severity: null,
      message: `${rule} in English`,
      suggestion: null,
      evidence: null,
      code: null,
      values: null,
    });
    const checks = [quality("text_contrast"), quality("text_size"), quality("safe_zone", "issue_found")];
    await openAd({ "POST /ads/5/verify": [[200, { ...PASSED, checks }]] });
    const rows = within(await screen.findByTestId("checks")).getAllByRole("listitem");
    expect(rows).toHaveLength(3);
    expect(rows[0]).toHaveTextContent("পেছনের রঙের ওপর লেখা স্পষ্ট দেখা যায়।");
    expect(rows[1]).toHaveTextContent("অক্ষরগুলো যথেষ্ট বড়।");
    expect(rows[2]).toHaveTextContent("safe_zone in English");
  });

  it("[UT-WEB-031] allows approving only after the checks passed, and leaving the app only after approving", async () => {
    let finish: (answer: Answer) => void = () => undefined;
    const checked = new Promise<Answer>((done) => (finish = done));
    const calls = await openAd({
      "GET /ads/5": [
        [200, AD],
        [200, AD],
        [200, APPROVED],
      ],
      "POST /ads/5/verify": [checked],
      "POST /ads/5/approve": [[200, APPROVED]],
    });
    const approve = await button("Approve");
    expect(approve).toBeDisabled();
    expect(screen.getByTestId("approval-hint")).toHaveTextContent("Checking the ad…");
    finish([200, PASSED]);
    await waitFor(() => {
      expect(approve).toBeEnabled();
    });
    expect(screen.getByTestId("download")).toBeDisabled();
    expect(screen.getByTestId("share")).toBeDisabled();

    await userEvent.click(approve);
    await waitFor(() => {
      expect(screen.getByTestId("share")).toBeEnabled();
    });
    expect(screen.getByTestId("download")).toBeEnabled();
    expect(screen.getByTestId("approve")).toBeDisabled();
    expect(screen.getByRole("heading", { level: 1 })).toHaveFocus();
    expect(count(calls, "POST /ads/5/approve")).toBe(1);
  });

  it("[UT-WEB-031] explains a problem and does not offer to approve", async () => {
    await openAd({ "POST /ads/5/verify": [[200, WRONG_PRICE]] });
    expect(await screen.findByText("Create the ad again.")).toBeInTheDocument();
    expect(screen.getByTestId("checks")).toHaveTextContent("Price: Issue foundThe product now costs 300.");
    expect(screen.getByTestId("approve")).toBeDisabled();
    expect(screen.getByRole("link", { name: "Change this ad" })).toHaveAttribute("href", "/create?ad=5");
  });

  it("[UT-WEB-031] does not call an empty run or an unknown result passed", async () => {
    await openAd({
      "POST /ads/5/verify": [
        [200, { ...PASSED, result: "cannot_verify", checks: [] }],
        [200, { ...PASSED, result: "?" }],
      ],
    });
    const result = await screen.findByTestId("check-result");
    expect(result).toHaveTextContent("Some checks could not be done.");
    await userEvent.click(await button("Check again"));
    await waitFor(() => {
      expect(screen.getByTestId("checks").children).toHaveLength(4);
    });
    expect(result).toHaveTextContent("Some checks could not be done.");
    expect(screen.getByTestId("approve")).toBeDisabled();
  });

  it("[UT-WEB-031] takes the approval back when the check finds a new problem", async () => {
    await openAd({
      "GET /ads/5": [
        [200, APPROVED],
        [200, { ...AD, status: "needs_fix" }],
      ],
      "POST /ads/5/verify": [[200, WRONG_PRICE]],
    });
    await waitFor(() => {
      expect(screen.getByTestId("ad-status")).toHaveTextContent("Needs a fix");
    });
    expect(screen.getByTestId("download")).toBeDisabled();
  });

  it("[UT-WEB-031] says so when the check fails, and tries again", async () => {
    await openAd({
      "POST /ads/5/verify": [
        [409, refusal("conflict", "This ad was changed.")],
        [200, PASSED],
      ],
    });
    expect(await screen.findByText("This ad was changed.")).toBeInTheDocument();
    expect(screen.getByTestId("approval-hint")).toHaveTextContent("has to be checked");
    await userEvent.click(await button("Check again"));
    expect(await screen.findByTestId("check-result")).toHaveTextContent("All checks passed.");
  });

  it("[UT-WEB-031] checks again when the server does not accept the approval", async () => {
    const calls = await openAd({ "POST /ads/5/approve": [[409, refusal("not_verified", "Check the ad first.")]] });
    await waitFor(() => {
      expect(screen.getByTestId("approve")).toBeEnabled();
    });
    await userEvent.click(screen.getByTestId("approve"));
    expect(await screen.findByText("Check the ad first.")).toBeInTheDocument();
    await waitFor(() => {
      expect(count(calls, "POST /ads/5/verify")).toBe(2);
    });
  });
});

describe("downloading and sharing", () => {
  const approved: Answers = { "GET /ads/5": [[200, APPROVED]] };
  const press = async (name: string) => {
    const wanted = await button(name);
    await waitFor(() => {
      expect(wanted).toBeEnabled();
    });
    await userEvent.click(wanted);
  };

  it("[UT-WEB-031] saves the picture under the product's name", async () => {
    await openAd(approved);
    await press("Download");
    expect(await screen.findByText("The picture is saved on your device.")).toBeInTheDocument();
    expect(saved).toEqual(["mustard-oil-fb.png"]);
  });

  it("[UT-WEB-031] asks for the ad again when the server refuses the download", async () => {
    const calls = await openAd({ ...approved, "GET /ads/5/download": [[409, refusal("not_approved", "Approve it.")]] });
    await press("Download");
    expect(await screen.findByText("Approve it.")).toBeInTheDocument();
    expect(saved).toEqual([]);
    expect(count(calls, "GET /ads/5")).toBeGreaterThan(2);
  });

  it("[UT-WEB-031] shares the file with the text of the chosen platform", async () => {
    const given = shareWindow(null);
    await openAd(approved);
    await userEvent.selectOptions(await screen.findByLabelText("Where will you post?"), "WhatsApp");
    const text = screen.getByLabelText<HTMLTextAreaElement>("Post text").value;
    expect(text).toContain("৳1,285 / 500 g");
    await press("Share");
    expect(await screen.findByText("Shared.")).toBeInTheDocument();
    expect(given).toHaveLength(1);
    expect(given[0].text).toBe(text);
    expect(given[0].files?.map(({ name, type }) => [name, type])).toEqual([["mustard-oil-fb.png", "image/png"]]);
    expect(saved).toEqual([]);
  });

  it("[UT-WEB-031] asks for one more click when the browser wants a fresh one, without loading the picture twice", async () => {
    const given = shareWindow("NotAllowedError", null);
    const calls = await openAd(approved);
    await press("Share");
    expect(await screen.findByText("The picture is ready. Press Share once more.")).toBeInTheDocument();
    await press("Share");
    expect(await screen.findByText("Shared.")).toBeInTheDocument();
    expect(given).toHaveLength(2);
    expect(count(calls, "GET /ads/5/download")).toBe(1);
  });

  it("[UT-WEB-031] saves the picture and copies the text when the browser keeps refusing", async () => {
    shareWindow("NotAllowedError", "NotAllowedError");
    await openAd(approved);
    await press("Share");
    await screen.findByText("The picture is ready. Press Share once more.");
    await press("Share");
    await waitFor(() => {
      expect(saved).toEqual(["mustard-oil-fb.png"]);
    });
  });

  it("[UT-WEB-031] says nothing when the person closes the share window", async () => {
    const given = shareWindow("AbortError");
    await openAd(approved);
    await press("Share");
    await waitFor(() => {
      expect(given).toHaveLength(1);
    });
    await waitFor(() => {
      expect(screen.getByTestId("share")).not.toHaveAttribute("aria-busy");
    });
    expect(screen.queryByRole("button", { name: "Close this message" })).toBeNull();
    expect(saved).toEqual([]);
  });

  it("[UT-WEB-031] saves the picture and copies the text where nothing can be shared", async () => {
    await openAd(approved);
    await press("Share");
    expect(await screen.findByText(/The picture is saved and the text is copied/)).toBeInTheDocument();
    expect(saved).toEqual(["mustard-oil-fb.png"]);
    expect(writeText.mock.calls[0][0]).toContain("Mustard oil");
  });

  it("[UT-WEB-031] copies the text alone, or selects it when that is not allowed", async () => {
    await openAd();
    const box = await screen.findByLabelText<HTMLTextAreaElement>("Post text");
    await userEvent.click(await button("Copy the text"));
    expect(await screen.findByText("Copied. Paste it into your post.")).toBeInTheDocument();
    writeText.mockRejectedValueOnce(new Error("no"));
    await userEvent.click(await button("Copy the text"));
    expect(await screen.findByText(/did not allow copying/)).toBeInTheDocument();
    expect(box.selectionEnd).toBe(box.value.length);
  });

  it("[UT-WEB-031] shares the picture alone when the product's facts cannot be loaded", async () => {
    const given = shareWindow(null);
    await openAd({ ...approved, "GET /products": [[400, refusal("bad", "No")]] });
    const wanted = await button("Share");
    await waitFor(
      () => {
        expect(wanted).toBeEnabled();
      },
      { timeout: 4000 },
    );
    await userEvent.click(wanted);
    await waitFor(() => {
      expect(given[0]?.text).toBe("");
    });
  });
});

describe("the history", () => {
  const VERSIONS = page([version(3, { current: true }), version(2, { approved: true })], "abc");

  it("[UT-WEB-031] shows the versions with their pictures, older ones when asked", async () => {
    await openAd({
      "GET /ads/5/versions": [VERSIONS, page([version(1)])],
      "POST /ads/5/verify": [new Promise<Answer>(() => undefined)], // a finished check asks for the history again
    });
    await waitFor(() => {
      expect(screen.getAllByTestId("version")).toHaveLength(2);
    });
    const [now, before] = screen.getAllByTestId("version");
    expect(now).toHaveTextContent("Shown now");
    expect(within(now).queryByRole("button")).toBeNull();
    expect(before).toHaveTextContent("Approved");
    expect(before.querySelector("img")?.src).toContain("/api/v1/ads/5/versions/2/image");
    await userEvent.click(await button("Show older versions"));
    await waitFor(() => {
      expect(screen.getAllByTestId("version")).toHaveLength(3);
    });
  });

  it("[UT-WEB-031] goes back to an earlier version, which is checked again", async () => {
    const reverted = { ...AD, headline: "Words 2" };
    const calls = await openAd({
      "GET /ads/5": [
        [200, APPROVED],
        [200, APPROVED],
        [200, reverted],
      ],
      "GET /ads/5/versions": [VERSIONS],
      "POST /ads/5/versions/2/revert": [[200, reverted]],
    });
    await waitFor(() => {
      expect(screen.getByTestId("download")).toBeEnabled();
    });
    await userEvent.click(await button("Use this version (2)"));
    expect(await screen.findByText(/Version 2 is back as a new version/)).toBeInTheDocument();
    expect(screen.getByTestId("download")).toBeDisabled();
    await waitFor(() => {
      expect(count(calls, "POST /ads/5/verify")).toBe(2);
    });
  });

  it("[UT-WEB-031] says why going back was refused", async () => {
    await openAd({
      "GET /ads/5/versions": [VERSIONS],
      "POST /ads/5/versions/2/revert": [[409, refusal("conflict", "The ad already shows this version.")]],
    });
    await userEvent.click(await button("Use this version (2)"));
    expect(await screen.findByText("The ad already shows this version.")).toBeInTheDocument();
  });
});

describe("the page itself", () => {
  it("[UT-WEB-031] speaks Bangla, but keeps the language of the ad in its post text", async () => {
    setLang("bn");
    await openAd();
    expect(await screen.findByTestId("check-result")).toHaveTextContent("সব যাচাইয়ে পাস করেছে।");
    expect(await screen.findByTestId("version")).toHaveTextContent("সংস্করণ ১");
    expect((await screen.findByTestId<HTMLTextAreaElement>("post-text")).value).toContain("৳1,285");
  });

  it.each([
    ["an ad of somebody else", "/ads/5"],
    ["an address without a number", "/ads/new"],
  ])("[UT-WEB-031] says that %s is not here", async (_what, address) => {
    await openAd({ "GET /ads/5": [[404, refusal("not_found", "Ad not found")]] }, address);
    expect(await screen.findByText("This ad is not here", {}, { timeout: 4000 })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Your ads" })).toHaveAttribute("href", "/dashboard");
  });

  it("[UT-WEB-031] offers another try when the ad cannot be loaded", async () => {
    await openAd({
      "GET /ads/5": [
        [400, refusal("bad", "No")],
        [400, refusal("bad", "No")],
        [200, AD],
      ],
    });
    await userEvent.click(await screen.findByRole("button", { name: "Try again" }, { timeout: 4000 }));
    expect(await screen.findByTestId("ad-name")).toHaveTextContent("Mustard oil");
  });
});
