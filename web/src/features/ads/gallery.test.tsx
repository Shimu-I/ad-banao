import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { Gallery } from "./routes/Gallery";
import { AD, APPROVED, OIL, page } from "./testing/records";

const PRODUCTS = page([OIL, { ...OIL, id: 8, name: "Honey" }]);
const cards = () => screen.findAllByTestId("ad-card");

beforeEach(() => {
  queryClient.clear();
  setLang("en");
});

describe("the gallery", () => {
  it("[UT-WEB-030] shows each ad with its picture and its status in words", async () => {
    const ads = [
      { ...APPROVED, id: 9 },
      { ...AD, id: 8, status: "verified" },
      { ...AD, id: 7, status: "needs_fix" },
      AD,
    ];
    fakeApi({ "GET /ads": [page(ads)], "GET /products": [PRODUCTS] });
    await renderPage(Gallery);
    const shown = await cards();
    expect(shown.map((card) => card.getAttribute("href"))).toEqual([9, 8, 7, 5].map((id) => `/ads/${String(id)}`));
    expect(screen.getAllByTestId("ad-status").map((chip) => chip.textContent)).toEqual([
      "Approved",
      "Checked",
      "Needs a fix",
      "Draft",
    ]);
    expect(shown[3]).toHaveTextContent("Mustard oil");
    expect(shown[3]).toHaveTextContent("Pure taste of home");
    expect(shown[3]).toHaveTextContent("1 Dec 2026");
    // The address changes with the ad, so the browser never shows an old picture.
    expect(shown[3].querySelector("img")?.src).toContain("/api/v1/ads/5/image?v=2026-12-02T06%3A00%3A00Z");
    await screen.findByLabelText("Product");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-030] speaks Bangla, dates included", async () => {
    setLang("bn");
    fakeApi({ "GET /ads": [page([AD])], "GET /products": [PRODUCTS] });
    await renderPage(Gallery);
    const [card] = await cards();
    expect(card).toHaveTextContent("খসড়া");
    expect(card).toHaveTextContent("২০২৬");
  });

  it("[UT-WEB-030] asks the server for the status and the product in the address", async () => {
    const asked: string[] = [];
    fakeApi({ "GET /ads": [page([AD])], "GET /products": [PRODUCTS] });
    const answer = globalThis.fetch;
    globalThis.fetch = (request) => {
      asked.push((request as Request).url);
      return answer(request);
    };
    const opened = await renderPage(Gallery, "/?status=draft&product=7");
    await cards();
    const query = new URL(asked.find((url) => url.includes("/ads?")) ?? "").searchParams;
    expect([query.get("status"), query.get("product_id")]).toEqual(["draft", "7"]);
    expect(screen.getByTestId("filter-draft")).toHaveAttribute("aria-current", "true");
    expect(screen.getByTestId("filter-approved")).toHaveAttribute("href", "/dashboard?status=approved&product=7");
    expect(screen.getByTestId("filter-all")).toHaveAttribute("href", "/dashboard?product=7");

    await userEvent.selectOptions(await screen.findByLabelText("Product"), "Honey");
    await userEvent.selectOptions(screen.getByLabelText("Product"), "All products");
    expect(opened).toEqual(["/dashboard?status=draft&product=8", "/dashboard?status=draft"]);
  });

  it("[UT-WEB-030] leaves out a filter that makes no sense", async () => {
    fakeApi({ "GET /ads": [page([AD])], "GET /products": [PRODUCTS] });
    await renderPage(Gallery, "/?status=toString&product=-1");
    await cards();
    expect(screen.getByTestId("filter-all")).toHaveAttribute("aria-current", "true");
  });

  it("[UT-WEB-030] loads the next page when asked, and only while there is one", async () => {
    fakeApi({ "GET /ads": [page([AD], "abc"), page([{ ...AD, id: 4 }])], "GET /products": [PRODUCTS] });
    await renderPage(Gallery);
    expect(await cards()).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "Show more ads" }));
    await waitFor(() => {
      expect(screen.getAllByTestId("ad-card")).toHaveLength(2);
    });
    expect(screen.queryByRole("button", { name: "Show more ads" })).toBeNull();
  });

  it("[UT-WEB-030] says how to start when there is no ad, and how to go on when none matches", async () => {
    fakeApi({ "GET /ads": [page([])], "GET /products": [PRODUCTS] });
    await renderPage(Gallery);
    expect(await screen.findByText("No ads yet")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "New ad" })).toHaveAttribute("href", "/create");
    expect(screen.queryByTestId("filter-all")).toBeNull();
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-030] keeps the filters while none matches", async () => {
    fakeApi({ "GET /ads": [page([])], "GET /products": [PRODUCTS] });
    await renderPage(Gallery, "/?status=approved");
    expect(await screen.findByText("No ads here")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Show all ads" })).toHaveAttribute("href", "/dashboard");
    expect(screen.getByTestId("filter-approved")).toBeInTheDocument();
  });

  it("[UT-WEB-030] offers another try when the list cannot be loaded", async () => {
    fakeApi({
      "GET /ads": [[400, refusal("bad", "No")], [400, refusal("bad", "No")], page([AD])],
      "GET /products": [PRODUCTS],
    });
    await renderPage(Gallery);
    await userEvent.click(await screen.findByRole("button", { name: "Try again" }, { timeout: 4000 }));
    expect(await cards()).toHaveLength(1);
  });
});
