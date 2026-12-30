import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { Briefs } from "./routes/Briefs";

const TIMES = { created_at: "2026-12-01T00:00:00Z", updated_at: "2026-12-01T00:00:00Z" };
const OIL = {
  id: 7,
  brand_id: 1,
  name: "Mustard oil",
  price: "285.00",
  original_price: null,
  currency: "BDT",
  image_path: "photos/a.jpg",
  is_archived: false,
  key_features: [],
  allowed_claims: [],
  ...TIMES,
};
const HONEY = { ...OIL, id: 8, name: "Honey", image_path: null };
const MOTHERS = {
  id: 12,
  name: "Young mothers",
  age_min: 22,
  age_max: 35,
  gender_focus: "women",
  location_type: null,
  language: "bn",
  reading_level: "simple",
  spending: "budget",
  interests: ["Cooking"],
  is_archived: false,
  ...TIMES,
};
const BRIEF = {
  id: 3,
  product_id: 7,
  product_name: "Mustard oil",
  goal: "sell_now",
  segment: "family_shoppers",
  audience_id: null,
  occasion: null,
  offer_text: null,
  offer_ends_on: null,
  language: "bn",
  size: "fb",
  notes: null,
  is_archived: false,
  ...TIMES,
};
const EMPTY_DRAFT = {
  product_id: null,
  goal: null,
  price: null,
  original_price: null,
  offer_text: null,
  segment: null,
  audience_id: null,
  occasion: null,
  language: null,
  size: null,
  inferred_fields: [],
  questions: [],
  source: "groq",
};
const page = (...items: object[]): Answer => [200, { items, next_cursor: null }];
const LISTS = {
  "GET /products": [page(OIL, HONEY)],
  "GET /audiences": [page(MOTHERS)],
  "GET /briefs": [page()],
};
const sheet = () => within(screen.getByRole("dialog"));
const box = (label: string) => sheet().getByLabelText(label);
const sent = (calls: { call: string; body: unknown }[], call: string) => calls.find((one) => one.call === call)?.body;
const openNew = async () => {
  await renderPage(Briefs);
  await userEvent.click((await screen.findAllByRole("button", { name: "Add a brief" }))[0]);
};

beforeEach(() => {
  queryClient.clear();
  setLang("en");
});

describe("the briefs page", () => {
  it("shows what each brief is for", async () => {
    fakeApi({ ...LISTS, "GET /briefs": [page(BRIEF, { ...BRIEF, id: 4, segment: null, audience_id: 12 })] });
    await renderPage(Briefs);
    const [family, own] = await screen.findAllByTestId("record-card");
    expect(family).toHaveTextContent("Mustard oil");
    expect(family).toHaveTextContent("Sell now");
    expect(family).toHaveTextContent("Family shoppers");
    expect(own).toHaveTextContent("Young mothers");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("sends a person without a product to the products page first", async () => {
    fakeApi({ ...LISTS, "GET /products": [page()] });
    await renderPage(Briefs);
    expect(await screen.findByRole("link", { name: "Add a product" })).toHaveAttribute("href", "/products");
    expect(screen.queryByRole("button", { name: "Add a brief" })).toBeNull();
  });

  it("makes a brief from three answers and leaves the price alone when it did not change", async () => {
    const calls = fakeApi({ ...LISTS, "GET /briefs": [page(), page(BRIEF)], "POST /briefs": [[201, BRIEF]] });
    await openNew();
    await userEvent.selectOptions(box("Product"), "Mustard oil");
    expect(box("Price (BDT)")).toHaveValue("285");
    await userEvent.selectOptions(box("What the ad should do"), "Sell now");
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    expect(await screen.findByTestId("record-name")).toHaveTextContent("Mustard oil");
    expect(sent(calls, "POST /briefs")).toEqual({
      product_id: 7,
      goal: "sell_now",
      segment: null,
      audience_id: null,
      occasion: null,
      offer_text: null,
      notes: null,
    });
    expect(calls.map(({ call }) => call)).not.toContain("PATCH /products/7");
  });

  it("saves a changed price in the product before the brief", async () => {
    const calls = fakeApi({
      ...LISTS,
      "PATCH /products/7": [[200, { ...OIL, price: "250.00" }]],
      "POST /briefs": [[201, BRIEF]],
    });
    await openNew();
    await userEvent.selectOptions(box("Product"), "Mustard oil");
    await userEvent.clear(box("Price (BDT)"));
    await userEvent.type(box("Price (BDT)"), "250");
    expect(sheet().getByText(/This changes the price of the product/)).toBeInTheDocument();
    await userEvent.selectOptions(box("What the ad should do"), "Sell now");
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(sent(calls, "PATCH /products/7")).toEqual({ price: "250", original_price: null });
    const writes = calls.map(({ call }) => call).filter((call) => !call.startsWith("GET"));
    expect(writes).toEqual(["PATCH /products/7", "POST /briefs"]);
  });

  it("says that a product without a photo cannot have a brief yet", async () => {
    const calls = fakeApi(LISTS);
    await openNew();
    await userEvent.selectOptions(box("Product"), "Honey");
    expect(sheet().getByText(/has no photo yet/)).toBeInTheDocument();
    await userEvent.selectOptions(box("What the ad should do"), "Sell now");
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(box("Product")).toHaveFocus();
    });
    expect(calls.map(({ call }) => call)).not.toContain("POST /briefs");
  });

  it("opens a saved brief; its product stays", async () => {
    const calls = fakeApi({
      ...LISTS,
      "GET /briefs": [page({ ...BRIEF, segment: null, audience_id: 12 })],
      "PATCH /briefs/3": [[200, BRIEF]],
    });
    await renderPage(Briefs);
    await userEvent.click(await screen.findByRole("button", { name: "Edit Mustard oil" }));
    expect(sheet().queryByLabelText("Product")).toBeNull();
    expect(sheet().queryByLabelText("Describe the ad in your own words")).toBeNull();
    expect(box("Buyers")).toHaveDisplayValue("Young mothers");
    await userEvent.selectOptions(box("Buyers"), "Family shoppers");
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(sent(calls, "PATCH /briefs/3")).toMatchObject({ segment: "family_shoppers", language: "bn", size: "fb" });
    expect(sent(calls, "PATCH /briefs/3")).not.toHaveProperty("product_id");
  });

  it("says that the product has to come back before its brief can", async () => {
    fakeApi({
      ...LISTS,
      "GET /briefs": [page({ ...BRIEF, is_archived: true })],
      "POST /briefs/3/restore": [[409, refusal("conflict", "Product is archived; restore it first")]],
    });
    await renderPage(Briefs);
    await userEvent.click(await screen.findByLabelText("Show archived"));
    await userEvent.click(screen.getByRole("button", { name: "Restore Mustard oil" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Restore the product first");
  });
});

describe("a brief from the seller's own words", () => {
  const describeAd = async (words: string) => {
    await userEvent.type(box("Describe the ad in your own words"), words);
    await userEvent.click(sheet().getByRole("button", { name: "Fill in the form" }));
  };

  it("fills in the form and shows each value it understood as a chip that leads to its box", async () => {
    const calls = fakeApi({
      ...LISTS,
      "POST /briefs/draft": [
        [
          200,
          {
            ...EMPTY_DRAFT,
            product_id: 7,
            goal: "offer",
            price: "250.00",
            original_price: "285.00",
            audience_id: 12,
            inferred_fields: ["product_id", "goal", "price", "original_price", "audience_id"],
          },
        ],
      ],
    });
    await openNew();
    await describeAd("Mustard oil 250, was 285, for young mothers");
    const chips = within(await sheet().findByRole("list", { name: "Filled in from your words" }));
    expect(chips.getAllByRole("button").map((chip) => chip.textContent)).toEqual([
      "Product: Mustard oil",
      "Price (BDT): 250",
      "Old price: 285",
      "What the ad should do: Offer or sale",
      "Buyers: Young mothers",
    ]);
    expect(box("Price (BDT)")).toHaveValue("250");
    expect(sent(calls, "POST /briefs/draft")).toEqual({ text: "Mustard oil 250, was 285, for young mothers" });
    expect(await accessibilityProblems()).toEqual([]);

    await userEvent.click(chips.getByRole("button", { name: /^What the ad should do/ }));
    expect(box("What the ad should do")).toHaveFocus();
    // A value the person changed is theirs, so its chip goes.
    await userEvent.selectOptions(box("What the ad should do"), "Sell now");
    expect(chips.queryByRole("button", { name: /^What the ad should do/ })).toBeNull();
    expect(chips.getAllByRole("button")).toHaveLength(4);
  });

  it("asks at most two things, and takes a question back once it is answered", async () => {
    fakeApi({
      ...LISTS,
      "POST /briefs/draft": [[200, { ...EMPTY_DRAFT, questions: ["product_id", "goal"] }]],
    });
    await openNew();
    await describeAd("something nice");
    const questions = within(await sheet().findByRole("list", { name: "Still needed" }));
    expect(questions.getAllByRole("button").map((question) => question.textContent)).toEqual([
      "Which product is the ad for?",
      "What should the ad do?",
    ]);
    await userEvent.click(questions.getByRole("button", { name: "Which product is the ad for?" }));
    expect(box("Product")).toHaveFocus();
    await userEvent.selectOptions(box("Product"), "Mustard oil");
    expect(questions.getAllByRole("button")).toHaveLength(1);
  });

  it("sends the product that is already chosen, and keeps what the words did not say", async () => {
    const calls = fakeApi({
      ...LISTS,
      "POST /briefs/draft": [[200, { ...EMPTY_DRAFT, product_id: 7, occasion: "eid", inferred_fields: ["occasion"] }]],
    });
    await openNew();
    await userEvent.selectOptions(box("Product"), "Mustard oil");
    await userEvent.selectOptions(box("What the ad should do"), "Sell now");
    await describeAd("for eid");
    expect(await sheet().findByRole("button", { name: "Occasion: Eid" })).toBeInTheDocument();
    expect(sent(calls, "POST /briefs/draft")).toEqual({ text: "for eid", product_id: 7 });
    expect(box("What the ad should do")).toHaveDisplayValue("Sell now");
    expect(box("Price (BDT)")).toHaveValue("285");
  });

  it("says so when nothing was understood, or when the words were refused", async () => {
    fakeApi({
      ...LISTS,
      "POST /briefs/draft": [
        [200, EMPTY_DRAFT],
        [429, refusal("rate_limited", "Too many requests, wait a minute")],
      ],
    });
    await openNew();
    await describeAd("hm");
    expect(await sheet().findByText(/Nothing was understood/)).toBeInTheDocument();
    await userEvent.click(sheet().getByRole("button", { name: "Fill in the form" }));
    expect(await sheet().findByText("Too many requests, wait a minute")).toBeInTheDocument();
  });
});

describe("the audiences of the briefs page", () => {
  const openAudiences = async (tab = "Audiences") => {
    await renderPage(Briefs);
    await userEvent.click(await screen.findByRole("tab", { name: tab }));
  };

  it("shows and makes own audiences", async () => {
    const calls = fakeApi({ ...LISTS, "POST /audiences": [[201, { ...MOTHERS, id: 13, name: "Students" }]] });
    await openAudiences();
    const card = await screen.findByTestId("record-card");
    expect(card).toHaveTextContent("22–35");
    expect(card).toHaveTextContent("Women");
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: "Add an audience" }));
    await userEvent.type(box("Name"), "Students");
    await userEvent.selectOptions(box("Where they live"), "Large city");
    await userEvent.type(box("Interests"), "Music{Enter}Sport");
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.click(sheet().getByRole("button", { name: "Save" }));
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(sent(calls, "POST /audiences")).toMatchObject({
      name: "Students",
      age_min: 18,
      location_type: "major_city",
      interests: ["Music", "Sport"],
    });
  });

  it("works on the Bangla page", async () => {
    setLang("bn");
    fakeApi(LISTS);
    await openAudiences("ক্রেতার দল");
    expect(await screen.findByTestId("record-card")).toHaveTextContent("২২–৩৫");
  });
});
