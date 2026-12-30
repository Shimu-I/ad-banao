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

const brand = (id: number, name: string, more: object = {}) => ({
  id,
  name,
  primary_colors: ["#1B4D34"],
  secondary_colors: [],
  fonts: ["Inter"],
  logo_path: null,
  tone_notes: null,
  palette: ["#1B4D34"],
  type_pair: null,
  vision: null,
  style_text: null,
  traits: [],
  words_always: [],
  words_never: [],
  whatsapp: null,
  page_name: null,
  delivery_area: null,
  is_archived: false,
  created_at: "2026-12-01T00:00:00Z",
  updated_at: "2026-12-01T00:00:00Z",
  ...more,
});
const GRAM = brand(1, "Shonar Gram");
const OLD = brand(2, "Old shop", { is_archived: true });
const page = (...items: object[]): Answer => [200, { items, next_cursor: null }];
const names = () => screen.queryAllByTestId("record-name").map((name) => name.textContent);
const sheet = () => within(screen.getByRole("dialog"));

beforeEach(() => {
  queryClient.clear();
  setLang("en");
  URL.createObjectURL = vi.fn(() => "blob:picture");
  URL.revokeObjectURL = vi.fn();
});

describe("the brands page", () => {
  it("[UT-WEB-026] lists the brands, and archived ones only when asked", async () => {
    fakeApi({ "GET /brands": [page(GRAM, OLD)] });
    await renderPage(Brands);
    await screen.findByText("Shonar Gram");
    expect(names()).toEqual(["Shonar Gram"]);
    await userEvent.click(screen.getByLabelText("Show archived"));
    expect(names()).toEqual(["Shonar Gram", "Old shop"]);
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-026] says what to do first, and offers a new try when the list does not load", async () => {
    fakeApi({ "GET /brands": [[400], [400], page()] });
    await renderPage(Brands);
    await userEvent.click(await screen.findByRole("button", { name: "Try again" }, { timeout: 4000 }));
    expect(await screen.findByText("No brands yet", {}, { timeout: 4000 })).toBeInTheDocument();
  });

  it("[UT-WEB-026] makes a brand with colours and a logo", async () => {
    const made = brand(5, "New shop");
    const calls = fakeApi({
      "GET /brands": [page(), page(made)],
      "POST /brands": [[201, made]],
      "POST /brands/5/logo": [[200, { brand: made, warnings: [{ code: "cmyk", message: "Colours may shift." }] }]],
    });
    await renderPage(Brands);
    await userEvent.click((await screen.findAllByRole("button", { name: "Add a brand" }))[0]);
    await userEvent.type(sheet().getByLabelText("Brand name"), " New shop ");
    await userEvent.click(sheet().getByRole("button", { name: "Add to main colours" }));
    await userEvent.upload(sheet().getByLabelText("Logo"), new File(["x"], "logo.png", { type: "image/png" }));
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(names()).toEqual(["New shop"]);
    expect(screen.getByText("Colours may shift.")).toBeInTheDocument();
    expect(calls.filter(({ call }) => call.startsWith("POST"))).toEqual([
      {
        call: "POST /brands",
        body: { name: "New shop", primary_colors: ["#1B4D34"], secondary_colors: [], tone_notes: null },
      },
      { call: "POST /brands/5/logo", body: { files: 1 } },
    ]);
  });

  it("[UT-WEB-026] asks for a name before anything is sent", async () => {
    const calls = fakeApi({ "GET /brands": [page(GRAM)] });
    await renderPage(Brands);
    await userEvent.click(await screen.findByRole("button", { name: "Add a brand" }));
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    expect(await sheet().findByText("Give the brand a name.")).toBeInTheDocument();
    expect(calls.some(({ call }) => call.startsWith("POST"))).toBe(false);
  });

  it("[UT-WEB-026] changes a brand without touching its fonts, which the form does not show", async () => {
    const calls = fakeApi({
      "GET /brands": [page(GRAM), page(brand(1, "Shonar Bari"))],
      "PATCH /brands/1": [
        [409, refusal("conflict", "taken")],
        [200, brand(1, "Shonar Bari")],
      ],
    });
    await renderPage(Brands);
    await userEvent.click(await screen.findByRole("button", { name: "Edit Shonar Gram" }));
    const name = sheet().getByLabelText("Brand name");
    expect(name).toHaveValue("Shonar Gram");
    await userEvent.clear(name);
    await userEvent.type(name, "Shonar Bari");
    await userEvent.click(sheet().getByRole("button", { name: "Remove #1B4D34" }));
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    expect(await sheet().findByText("You already have a brand with this name.")).toBeInTheDocument();
    expect(name).toHaveValue("Shonar Bari");

    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(names()).toEqual(["Shonar Bari"]);
    });
    expect(calls.findLast(({ call }) => call.startsWith("PATCH"))?.body).toEqual({
      name: "Shonar Bari",
      primary_colors: [],
      secondary_colors: [],
      tone_notes: null,
    });
  });

  it("[UT-WEB-026] does not make the brand twice when only its logo was refused", async () => {
    const made = brand(5, "New shop");
    const calls = fakeApi({
      "GET /brands": [page(GRAM), page(GRAM, made)],
      "POST /brands": [[201, made]],
      "PATCH /brands/5": [[200, made]],
      "POST /brands/5/logo": [
        [422, refusal("too_small", "The image is too small.")],
        [200, { brand: made, warnings: [] }],
      ],
    });
    await renderPage(Brands);
    await userEvent.click(await screen.findByRole("button", { name: "Add a brand" }));
    await userEvent.type(sheet().getByLabelText("Brand name"), "New shop");
    await userEvent.upload(sheet().getByLabelText("Logo"), new File(["x"], "logo.png", { type: "image/png" }));
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    expect(
      await sheet().findByText(/The details are saved, but not the picture\. The image is too small\./),
    ).toBeVisible();
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(calls.map(({ call }) => call).filter((call) => !call.startsWith("GET"))).toEqual([
      "POST /brands",
      "POST /brands/5/logo",
      "PATCH /brands/5",
      "POST /brands/5/logo",
    ]);
  });

  it("[UT-WEB-026] hides an archived brand at once, and brings it back when the server refuses", async () => {
    let answer: (value: Answer) => void = () => undefined;
    fakeApi({
      "GET /brands": [page(GRAM)],
      "POST /brands/1/archive": [
        new Promise<Answer>((resolve) => {
          answer = resolve;
        }),
      ],
    });
    await renderPage(Brands);
    await userEvent.click(await screen.findByRole("button", { name: "Archive Shonar Gram" }));
    await waitFor(() => {
      expect(names()).toEqual([]);
    });
    answer([500]);
    expect(await screen.findByText("Shonar Gram")).toBeInTheDocument();
    expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong. Try again.");
  });

  it("[UT-WEB-026] restores a brand, unless another one took its name", async () => {
    const back = { ...OLD, is_archived: false };
    fakeApi({
      "GET /brands": [page(OLD), page(back)],
      "POST /brands/2/restore": [
        [409, refusal("conflict", "taken")],
        [200, back],
      ],
    });
    await renderPage(Brands);
    await userEvent.click(await screen.findByLabelText("Show archived"));
    await userEvent.click(screen.getByRole("button", { name: "Restore Old shop" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("another brand has this name now");
    await userEvent.click(screen.getByRole("button", { name: "Restore Old shop" }));
    expect(await screen.findByRole("button", { name: "Archive Old shop" })).toBeInTheDocument();
  });
});

describe("the limits of the brand form", () => {
  it.each([
    ["name", 200],
    ["tone_notes", 2000],
  ])("[UT-WEB-026] %s is as long as the API allows", (field, limit) => {
    const empty = { name: "Shop", primary_colors: [], secondary_colors: [], tone_notes: "" };
    expect(longest("BrandCreate", field)).toBe(limit);
    expect(brandSchema.safeParse({ ...empty, [field]: "x".repeat(limit) }).success).toBe(true);
    expect(brandSchema.safeParse({ ...empty, [field]: "x".repeat(limit + 1) }).success).toBe(false);
  });
});
