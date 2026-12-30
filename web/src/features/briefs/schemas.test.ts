import { describe, expect, it } from "vitest";

import { longest } from "@/shared/testing/contract";

import type { Brief } from "./api";
import { audienceBody, audienceForm, audienceSchema, briefBody, briefForm, briefSchema } from "./schemas";

const NEW = { ...briefForm(null, null), product_id: "7", price: "285", goal: "sell_now" };
const problems = (change: object, savedEnd = "") =>
  Object.fromEntries(
    (briefSchema(savedEnd).safeParse({ ...NEW, ...change }).error?.issues ?? []).map(({ path, message }) => [
      path.join("."),
      message,
    ]),
  );
const audienceProblems = (change: object) =>
  Object.fromEntries(
    (audienceSchema.safeParse({ ...audienceForm(null), name: "Mothers", ...change }).error?.issues ?? []).map(
      ({ path, message }) => [path.join("."), message],
    ),
  );

describe("the brief form", () => {
  it("needs a product, a price and a goal, and nothing else", () => {
    expect(problems({ product_id: "", price: "", goal: "" })).toEqual({
      product_id: "briefs.eproduct",
      price: "briefs.eprice",
      goal: "briefs.egoal",
    });
    expect(problems({})).toEqual({});
  });

  it("sends only what was chosen, so the server picks the rest", () => {
    expect(briefBody(briefSchema("").parse(NEW), null)).toEqual({
      goal: "sell_now",
      segment: null,
      audience_id: null,
      occasion: null,
      offer_text: null,
      notes: null,
    });
  });

  it("sends the buyers as a group of the playbook or as an own audience", () => {
    const body = (buyers: string) => briefBody(briefSchema("").parse({ ...NEW, buyers }), null);
    expect(body("family_shoppers")).toMatchObject({ segment: "family_shoppers", audience_id: null });
    expect(body("12")).toMatchObject({ segment: null, audience_id: 12 });
  });

  it("asks for the offer and for the festival when the choices need them", () => {
    expect(problems({ goal: "offer" })).toEqual({ offer_text: "briefs.eoffer" });
    expect(problems({ goal: "offer", offer_text: "Buy 2 get 1" })).toEqual({});
    expect(problems({ goal: "offer", original_price: "350" })).toEqual({});
    expect(problems({ buyers: "festive_shoppers" })).toEqual({ occasion: "briefs.eoccasion" });
    expect(problems({ buyers: "festive_shoppers", occasion: "eid" })).toEqual({});
  });

  it("refuses a last day that is over, unless it was saved so before", () => {
    expect(problems({ offer_ends_on: "2020-01-01" })).toEqual({ offer_ends_on: "briefs.eends" });
    expect(problems({ offer_ends_on: "2020-01-01" }, "2020-01-01")).toEqual({});
    expect(problems({ offer_ends_on: "2999-01-01" })).toEqual({});
  });

  it("does not send a last day that did not change", () => {
    const saved = { id: 3, product_id: 7, offer_ends_on: "2020-01-01" } as Brief;
    const form = (offer_ends_on: string) => briefSchema("2020-01-01").parse({ ...NEW, offer_ends_on });
    expect(briefBody(form("2020-01-01"), saved)).not.toHaveProperty("offer_ends_on");
    expect(briefBody(form(""), saved)).toHaveProperty("offer_ends_on", null);
  });

  it.each([
    ["offer_text", 200],
    ["notes", 500],
  ])("%s is as long as the API allows", (field, limit) => {
    expect(longest("BriefCreate", field)).toBe(limit);
    expect(problems({ [field]: "x".repeat(limit) })).toEqual({});
    expect(Object.keys(problems({ [field]: "x".repeat(limit + 1) }))).toEqual([field]);
  });
});

describe("the audience form", () => {
  it("needs only a name; any place and any spending are sent as null", () => {
    expect(audienceProblems({ name: " " })).toEqual({ name: "audiences.ename" });
    expect(
      audienceBody(audienceSchema.parse({ ...audienceForm(null), name: "Mothers", interests: "Food\n\n" })),
    ).toEqual({
      name: "Mothers",
      age_min: 18,
      age_max: 65,
      gender_focus: "any",
      location_type: null,
      language: "bn",
      reading_level: "everyday",
      spending: null,
      interests: ["Food"],
    });
  });

  it("refuses ages that cannot be right and too many interests", () => {
    expect(audienceProblems({ age_min: "12" })).toEqual({ age_min: "audiences.eage" });
    expect(audienceProblems({ age_max: "" })).toEqual({ age_max: "audiences.eage" });
    expect(audienceProblems({ age_min: "40", age_max: "30" })).toEqual({ age_max: "audiences.eages" });
    expect(audienceProblems({ interests: "x\n".repeat(11) })).toEqual({ interests: "audiences.einterests" });
  });

  it("a name is as long as the API allows", () => {
    expect(longest("AudienceCreate", "name")).toBe(100);
    expect(audienceProblems({ name: "x".repeat(101) })).toEqual({ name: "audiences.enameLong" });
  });
});
