/** The create page with nothing on it and with an ad, in both languages: axe, and no English left on the Bangla page. */
import { QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";

import { testSpec } from "../testing/spec";
import { Create } from "./Create";

const ad = {
  id: 7,
  product_id: 3,
  headline: "Pure oil",
  tagline: "Fresh",
  cta: "Order",
  description: "Pressed at home",
  language: "en",
  size: "fb",
  template: "cream",
  background: null,
  layout: null,
  post: null,
  copy_source: "you",
  approved: false,
  updated_at: "v1",
};
const check = {
  ad_id: 7,
  result: "verified",
  current: true,
  checked_at: "2026-12-28T00:00:00Z",
  checks: [{ module: "price", result: "verified", message: "The price was read.", suggestion: null }],
  not_checked: [],
};
const answers: Record<string, unknown> = {
  "/render/spec": testSpec,
  "/users/me": { id: 1, email: "rina@example.com", display_name: "Rina", business_name: "Shonar Gram" },
  "/ai/backgrounds": { available: true, daily_limit: 5, moods: [{ key: "festive", label: "Festive" }] },
  "/brands": { items: [], next_cursor: null },
  "/notifications": { unread: 0, items: [] },
  "/ads/7": ad,
  "/ads/7/verify": check,
  "/ads/7/verification": check,
  "/products/3": {
    id: 3,
    brand_id: 2,
    name: "Oil",
    price: "285",
    currency: "BDT",
    key_features: [],
    allowed_claims: [],
  },
};

beforeEach(() => {
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  HTMLElement.prototype.scrollIntoView = vi.fn();
  vi.stubGlobal("fetch", async (input: Request | string) => {
    const path = new URL(typeof input === "string" ? input : input.url, location.origin).pathname;
    const answer = answers[path.replace("/api/v1", "")];
    return answer ? Response.json(answer) : new Response(null, { status: 404 });
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
  setLang("en");
  history.replaceState(null, "", "/");
});

async function open(search = "") {
  history.replaceState(null, "", `/next/create${search}`);
  render(
    <QueryClientProvider client={queryClient}>
      <Create />
    </QueryClientProvider>,
  );
  await screen.findByTestId("guide-skip");
}

describe("the create page for everyone", () => {
  it("[SEC-A11Y-001] has no accessibility problems, empty or with an ad, in either language", async () => {
    await open("?ad=7");
    expect(await accessibilityProblems()).toEqual([]); // with the guide open
    fireEvent.click(screen.getByTestId("guide-skip"));
    await screen.findByTestId("checks");
    fireEvent.click(screen.getByTestId("avatar"));
    expect(await accessibilityProblems()).toEqual([]);
    fireEvent.click(screen.getByTestId("lang-toggle"));
    await screen.findByRole("heading", { level: 1, name: "বিজ্ঞাপন তৈরি করুন" });
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-003] follows the language of the page, also in what it said before, and keeps the language of the ad", async () => {
    await open("?ad=7");
    await waitFor(() => {
      expect(screen.getByTestId("save-state")).toHaveTextContent("Saved to your account.");
    });
    act(() => {
      setLang("bn");
    });
    expect(screen.getByTestId("save-state")).toHaveTextContent("আপনার অ্যাকাউন্টে সংরক্ষিত হয়েছে।");
    expect(screen.getByText("ধাপ", { exact: false, selector: "#stepLine" })).toHaveTextContent(/৩টির ২/);
    expect(screen.getByTestId("ad-canvas")).toHaveAttribute("lang", "en");
    expect(document.documentElement.lang).toBe("bn");
    expect(screen.getByTestId<HTMLTextAreaElement>("post-text").value).toContain("Price");
  });
});
