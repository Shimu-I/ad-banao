import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { Products } from "./routes/Products";

const brand = (id: number, name: string, is_archived = false) => ({ id, name, is_archived });
const OIL = {
  id: 7,
  brand_id: 1,
  name: "Mustard oil",
  description: null,
  price: "1285.00",
  original_price: null,
  currency: "BDT",
  unit: "500 g",
  specs: { origin: "Bogura" },
  allowed_claims: ["Cold pressed"],
  key_features: ["Pure", "Fresh"],
  image_path: "photos/a.jpg",
  image_sha256: "a",
  is_archived: false,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};
const page = (...items: object[]): Answer => [200, { items, next_cursor: null }];
const BRANDS = page(brand(1, "Shonar Gram"), brand(2, "Old shop", true));
const names = () => screen.queryAllByTestId("record-name").map((name) => name.textContent);
const sheet = () => within(screen.getByRole("dialog"));

beforeEach(() => {
  queryClient.clear();
  setLang("en");
  URL.createObjectURL = vi.fn(() => "blob:picture");
  URL.revokeObjectURL = vi.fn();
});

describe("the products page", () => {
  it("[UT-WEB-027] shows each product with its photo, brand, price and unit", async () => {
    fakeApi({ "GET /brands": [BRANDS], "GET /products": [page(OIL, { ...OIL, id: 8, name: "Honey", price: null })] });
    await renderPage(Products);
    const [oil, honey] = await screen.findAllByTestId("record-card");
    expect(oil).toHaveTextContent("Shonar Gram");
    expect(oil).toHaveTextContent("৳1,285 · 500 g");
    expect(oil.querySelector("img")?.src).toContain("/api/v1/products/7/photo?v=2026");
    expect(honey).toHaveTextContent("No price yet");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-027] writes the price in Bangla digits on the Bangla page", async () => {
    setLang("bn");
    fakeApi({ "GET /brands": [BRANDS], "GET /products": [page(OIL)] });
    await renderPage(Products);
    expect(await screen.findByTestId("record-card")).toHaveTextContent("১,২৮৫");
  });

  it("[UT-WEB-027] sends a person without a brand to the brands page first", async () => {
    fakeApi({ "GET /brands": [page(brand(2, "Old shop", true))], "GET /products": [page()] });
    await renderPage(Products);
    expect(await screen.findByRole("link", { name: "Add a brand" })).toHaveAttribute("href", "/brands");
    expect(screen.queryByRole("button", { name: "Add a product" })).toBeNull();
  });

  it("[UT-WEB-027] makes a product under an active brand, with its photo", async () => {
    const calls = fakeApi({
      "GET /brands": [BRANDS],
      "GET /products": [page(), page(OIL)],
      "POST /products": [[201, OIL]],
      "POST /products/7/image": [[200, { product: OIL, warnings: [] }]],
    });
    await renderPage(Products);
    await userEvent.click((await screen.findAllByRole("button", { name: "Add a product" }))[0]);
    // The only active brand is already chosen; the archived one is not offered.
    expect(sheet().getByLabelText("Brand")).toHaveDisplayValue("Shonar Gram");
    expect(sheet().queryByRole("option", { name: "Old shop" })).toBeNull();
    await userEvent.type(sheet().getByLabelText("Product name"), "Mustard oil");
    await userEvent.type(sheet().getByLabelText("Price"), "1,285");
    await userEvent.type(sheet().getByLabelText("Key features"), "Pure{Enter}Fresh");
    await userEvent.upload(sheet().getByLabelText("Photo"), new File(["x"], "oil.jpg", { type: "image/jpeg" }));
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(names()).toEqual(["Mustard oil"]);
    });
    expect(calls.filter(({ call }) => call.startsWith("POST"))).toEqual([
      {
        call: "POST /products",
        body: {
          brand_id: 1,
          name: "Mustard oil",
          price: "1,285",
          original_price: null,
          currency: "BDT",
          unit: null,
          description: null,
          key_features: ["Pure", "Fresh"],
          allowed_claims: [],
        },
      },
      { call: "POST /products/7/image", body: { files: 1 } },
    ]);
  });

  it("[UT-WEB-027] opens a product as it was saved, and names the box the server refused", async () => {
    const details = [{ loc: ["body", "unit"], msg: "Value error, cannot read" }];
    const calls = fakeApi({
      "GET /brands": [BRANDS],
      "GET /products": [page(OIL)],
      "PATCH /products/7": [[422, refusal("validation_error", "Invalid", details)]],
    });
    await renderPage(Products);
    await userEvent.click(await screen.findByRole("button", { name: "Edit Mustard oil" }));
    expect(sheet().getByLabelText("Price")).toHaveValue("1285");
    expect(sheet().getByLabelText("Key features")).toHaveValue("Pure\nFresh");
    expect(sheet().queryByLabelText("Brand")).toBeNull(); // a product stays with its brand
    await userEvent.clear(sheet().getByLabelText("Unit"));
    await userEvent.type(sheet().getByLabelText("Unit"), "a lot");
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(sheet().getByLabelText("Unit")).toBeInvalid();
    });
    expect(sheet().getByText(/Write an amount and a unit/)).toBeInTheDocument();
    const sent = calls.find(({ call }) => call.startsWith("PATCH"))?.body;
    expect(sent).toMatchObject({ price: "1285", unit: "a lot" });
    expect(sent).not.toHaveProperty("specs"); // not in the form, so left as they are
  });

  it.each([
    ["en", "This photo is too small", "Send the original photo, not a screenshot"],
    ["bn", "ছবিটি খুব ছোট", "স্ক্রিনশট নয়, আসল ছবিটি দিন"],
  ] as const)("[REG-047] says in %s that a photo is too small, and keeps what was typed", async (lang, why, advice) => {
    setLang(lang);
    fakeApi({
      "GET /brands": [BRANDS],
      "GET /products": [page(OIL)],
      "PATCH /products/7": [[200, OIL]],
      "POST /products/7/image": [[422, refusal("too_small", "The image is 200x200.")]],
    });
    await renderPage(Products);
    await userEvent.click(await screen.findByRole("button", { name: /Edit Mustard oil|Mustard oil সম্পাদনা/ }));
    await userEvent.clear(screen.getByTestId("field-price"));
    await userEvent.type(screen.getByTestId("field-price"), "300");
    await userEvent.upload(screen.getByTestId("field-picture"), new File(["x"], "a.png", { type: "image/png" }));
    await userEvent.click(screen.getByTestId("form-save"));
    await waitFor(() => {
      expect(screen.getByTestId("form-problem")).toHaveTextContent(why);
    });
    expect(screen.getByTestId("form-problem")).toHaveTextContent(advice);
    expect(screen.getByTestId("form-problem")).not.toHaveTextContent("200x200");
    expect(screen.getByTestId("field-price")).toHaveValue("300");
  });

  it.each([
    ["en", "Send the original photo, not a screenshot"],
    ["bn", "স্ক্রিনশট নয়, আসল ছবিটি দিন"],
  ] as const)("[REG-047] saves a small photo and says in %s what would be better", async (lang, advice) => {
    setLang(lang);
    const warnings = [
      { code: "low_resolution", message: "The image is 400x400." },
      { code: "cmyk", message: "Colours may shift." },
    ];
    fakeApi({
      "GET /brands": [BRANDS],
      "GET /products": [page(OIL)],
      "PATCH /products/7": [[200, OIL]],
      "POST /products/7/image": [[200, { product: OIL, warnings }]],
    });
    await renderPage(Products);
    await userEvent.click(await screen.findByRole("button", { name: /Edit Mustard oil|Mustard oil সম্পাদনা/ }));
    await userEvent.upload(screen.getByTestId("field-picture"), new File(["x"], "a.png", { type: "image/png" }));
    await userEvent.click(screen.getByTestId("form-save"));
    expect(await screen.findByText(new RegExp(advice))).toBeInTheDocument();
    expect(screen.getByText("Colours may shift.")).toBeInTheDocument(); // a remark without words of our own
    expect(screen.queryByText(/400x400/)).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("[UT-WEB-027] says that the brand has to come back before its product can", async () => {
    fakeApi({
      "GET /brands": [BRANDS],
      "GET /products": [page({ ...OIL, brand_id: 2, is_archived: true })],
      "POST /products/7/restore": [[409, refusal("conflict", "Brand is archived; restore it first")]],
    });
    await renderPage(Products);
    await userEvent.click(await screen.findByLabelText("Show archived"));
    await userEvent.click(screen.getByRole("button", { name: "Restore Mustard oil" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Restore the brand first");
  });
});
