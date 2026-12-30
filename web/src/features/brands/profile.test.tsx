/** The brand profile in the form (P5-06). Proposed cases: UT-WEB-047 and 048 in docs/agent/P1-25-proposed-cases.md. */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { longest } from "@/shared/testing/contract";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { Brands } from "./routes/Brands";
import { brandSchema } from "./schemas";

const SHOP = {
  id: 1,
  name: "Shonar Gram",
  primary_colors: ["#1B4D34"],
  secondary_colors: ["#FFFFFF"],
  palette: ["#1B4D34", "#FFFFFF"],
  fonts: [],
  type_pair: "warm",
  logo_path: "brands/logo.png",
  tone_notes: null,
  vision: "Pure food",
  style_text: null,
  traits: ["premium", "calm"],
  words_always: ["Pure", "Fresh"],
  words_never: ["cheap"],
  whatsapp: "+8801711223344",
  page_name: "Shonar Gram",
  delivery_area: "Dhaka",
  is_archived: false,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
};
const page = (...items: object[]): Answer => [200, { items, next_cursor: null }];
const sheet = () => within(screen.getByRole("dialog"));
const save = () => userEvent.click(sheet().getByRole("button", { name: "Save" }));
const closed = () =>
  waitFor(() => {
    expect(screen.queryByRole("dialog")).toBeNull();
  });
const open = async (name: string) => {
  await renderPage(Brands);
  await userEvent.click((await screen.findAllByRole("button", { name }))[0]);
};

beforeEach(() => {
  queryClient.clear();
  setLang("en");
  URL.createObjectURL = vi.fn(() => "blob:picture");
  URL.revokeObjectURL = vi.fn();
});

describe("the profile in the brand form", () => {
  it("saves everything that was filled in", async () => {
    const calls = fakeApi({ "GET /brands": [page()], "POST /brands": [[201, SHOP]] });
    await open("Add a brand");
    const type = (label: string, text: string) => userEvent.type(sheet().getByLabelText(label), text);
    await type("Brand name", "Shonar Gram");
    await type("What your brand stands for", "Pure food");
    await userEvent.click(sheet().getByLabelText("Calm"));
    await userEvent.click(sheet().getByLabelText("Premium"));
    await type("How your ads should look", "Bright");
    await userEvent.selectOptions(sheet().getByLabelText("Fonts"), "Warm");
    await type("Words to use", "Pure{enter}{enter} Fresh ");
    await type("Words to avoid", "cheap");
    await type("WhatsApp number", "01711-223344");
    await type("Page name", "Shonar Gram");
    await type("Where you deliver", "Dhaka");
    expect(await accessibilityProblems()).toEqual([]);
    await save();
    await closed();

    expect(calls.find(({ call }) => call.startsWith("POST"))?.body).toEqual({
      name: "Shonar Gram",
      primary_colors: [],
      secondary_colors: [],
      tone_notes: null,
      vision: "Pure food",
      traits: ["premium", "calm"],
      style_text: "Bright",
      type_pair: "warm",
      words_always: ["Pure", "Fresh"],
      words_never: ["cheap"],
      whatsapp: "01711-223344",
      page_name: "Shonar Gram",
      delivery_area: "Dhaka",
    });
  });

  it("shows what is saved, and sends only the parts of the profile that changed", async () => {
    const calls = fakeApi({ "GET /brands": [page(SHOP)], "PATCH /brands/1": [[200, SHOP]] });
    await open("Edit Shonar Gram");
    expect(sheet().getByLabelText("What your brand stands for")).toHaveValue("Pure food");
    expect(sheet().getByLabelText("Fonts")).toHaveValue("warm");
    expect(sheet().getByLabelText("Words to use")).toHaveValue("Pure\nFresh");
    expect(sheet().getByLabelText("WhatsApp number")).toHaveValue("+8801711223344");
    expect(sheet().getByLabelText("Calm")).toBeChecked();
    await userEvent.click(sheet().getByLabelText("Calm"));
    await userEvent.clear(sheet().getByLabelText("WhatsApp number"));
    await userEvent.selectOptions(sheet().getByLabelText("Fonts"), "Choose for me");
    await save();
    await closed();

    expect(calls.find(({ call }) => call.startsWith("PATCH"))?.body).toEqual({
      name: "Shonar Gram",
      primary_colors: ["#1B4D34"],
      secondary_colors: ["#FFFFFF"],
      tone_notes: null,
      traits: ["premium"],
      type_pair: null,
      whatsapp: null,
    });
  });

  it("clears a box that was saved while the logo was refused", async () => {
    const calls = fakeApi({
      "GET /brands": [page()],
      "POST /brands": [[201, SHOP]],
      "POST /brands/1/logo": [[422, refusal("too_small", "The image is too small.")]],
      "PATCH /brands/1": [[200, SHOP]],
    });
    await open("Add a brand");
    await userEvent.type(sheet().getByLabelText("Brand name"), "Shonar Gram");
    await userEvent.type(sheet().getByLabelText("Page name"), "Wrong");
    await userEvent.upload(sheet().getByLabelText("Logo"), new File(["x"], "logo.png", { type: "image/png" }));
    await save();
    await sheet().findByText(/not the picture/);
    await userEvent.clear(sheet().getByLabelText("Page name"));
    await save();
    await waitFor(() => {
      expect(calls.find(({ call }) => call.startsWith("PATCH"))?.body).toMatchObject({ page_name: null });
    });
  });

  it("lets a person choose three traits and no more", async () => {
    fakeApi({ "GET /brands": [page(SHOP)] });
    await open("Edit Shonar Gram");
    await userEvent.click(sheet().getByLabelText("Bold"));
    expect(sheet().getByLabelText("Modern")).toBeDisabled();
    await userEvent.click(sheet().getByLabelText("Calm"));
    expect(sheet().getByLabelText("Modern")).toBeEnabled();
  });

  it("marks the number the server refused, and a word that is in both lists", async () => {
    const wrong = refusal("invalid_request", "Not valid", [{ loc: ["body", "whatsapp"], msg: "Value error, no" }]);
    const calls = fakeApi({ "GET /brands": [page(SHOP)], "PATCH /brands/1": [[422, wrong]] });
    await open("Edit Shonar Gram");
    const never = sheet().getByLabelText("Words to avoid");
    await userEvent.type(never, "{enter}FRESH");
    await save();
    expect(await sheet().findByText("A word cannot be both one to use and one to avoid.")).toBeVisible();
    expect(calls.some(({ call }) => call.startsWith("PATCH"))).toBe(false);

    await userEvent.clear(never);
    await save();
    expect(await sheet().findByText(/Write the whole number/)).toBeVisible();
    expect(sheet().getByLabelText("WhatsApp number")).toBeInvalid();
    expect(sheet().queryByTestId("form-problem")).toBeNull();
  });
});

describe("the colours in the brand form", () => {
  it("come from the saved logo, or from the one just chosen", async () => {
    const calls = fakeApi({
      "GET /brands": [page(SHOP)],
      "GET /brands/1/logo/colors": [[200, { colors: ["#C8102E", "#FFFFFF"] }]],
      "POST /brands/logo-colors": [[200, { colors: ["#111111"] }], [200, { colors: [] }], [500]],
    });
    await open("Edit Shonar Gram");
    const take = () => userEvent.click(sheet().getByRole("button", { name: "Take the colours from the logo" }));
    await take();
    const main = within(sheet().getByRole("group", { name: "Main colours" }));
    const others = within(sheet().getByRole("group", { name: "Other colours" }));
    expect(await main.findByRole("button", { name: "Remove #C8102E" })).toBeVisible();
    expect(others.getByRole("button", { name: "Remove #FFFFFF" })).toBeVisible();
    expect(main.queryByRole("button", { name: "Remove #1B4D34" })).toBeNull();

    await userEvent.upload(sheet().getByLabelText("Logo"), new File(["x"], "logo.png", { type: "image/png" }));
    await take();
    expect(await main.findByRole("button", { name: "Remove #111111" })).toBeVisible();
    expect(others.queryAllByRole("listitem")).toEqual([]);

    await take();
    expect(await sheet().findByText(/No colours were found/)).toBeVisible();
    await take();
    expect(await sheet().findByText("Something went wrong. Try again.")).toBeVisible();
    expect(main.getByRole("button", { name: "Remove #111111" })).toBeVisible();
    expect(calls.filter(({ call }) => call.startsWith("PATCH"))).toEqual([]);
  });

  it("are five in all, and a brand without a logo has nothing to take them from", async () => {
    const five = { ...SHOP, logo_path: null, primary_colors: ["#111111", "#222222", "#333333", "#444444"] };
    fakeApi({ "GET /brands": [page(five)] });
    await open("Edit Shonar Gram");
    expect(sheet().queryByRole("button", { name: "Take the colours from the logo" })).toBeNull();
    expect(sheet().queryByRole("button", { name: "Add to main colours" })).toBeNull();
    await userEvent.click(sheet().getByRole("button", { name: "Remove #FFFFFF" }));
    expect(sheet().getByRole("button", { name: "Add to main colours" })).toBeVisible();
  });
});

describe("the limits of the profile", () => {
  it.each([
    ["vision", 300],
    ["style_text", 500],
    ["whatsapp", 40],
    ["page_name", 100],
    ["delivery_area", 200],
  ])("%s is as long as the API allows", (field, limit) => {
    const empty = { name: "Shop", primary_colors: [], secondary_colors: [], tone_notes: "" };
    expect(longest("BrandCreate", field)).toBe(limit);
    expect(brandSchema.safeParse({ ...empty, [field]: "x".repeat(limit) }).success).toBe(true);
    expect(brandSchema.safeParse({ ...empty, [field]: "x".repeat(limit + 1) }).success).toBe(false);
  });
});
