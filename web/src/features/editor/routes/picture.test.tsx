import { QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { testSpec } from "../testing/spec";
import { queryClient } from "@/shared/api/queryClient";
import { Create } from "./Create";

const ad = {
  id: 7,
  product_id: 3,
  headline: "Pure oil",
  tagline: "Fresh",
  cta: "Order",
  description: null,
  language: "en",
  size: "fb",
  template: "cream",
  background: null,
  layout: null,
  post: null,
  copy_source: "basic",
  approved: false,
  updated_at: "v1",
};
const product = {
  id: 3,
  brand_id: 2,
  name: "Oil",
  price: "285",
  currency: "BDT",
  key_features: [],
  allowed_claims: [],
};

let previews: Record<string, unknown>[];
let previewStatus: number;

beforeEach(() => {
  previews = [];
  previewStatus = 200;
  let made = 0;
  URL.createObjectURL = vi.fn(() => `blob:preview-${String(++made)}`);
  URL.revokeObjectURL = vi.fn();
  history.replaceState(null, "", "/create?ad=7");
  localStorage.setItem("adbanao-guide-hidden", "1");
  const answers: Record<string, unknown> = {
    "/render/spec": testSpec,
    "/users/me": { id: 1, email: "rina@example.com", display_name: "Rina", role: "user" },
    "/ads/7": ad,
    "/products/3": product,
    "/brands": { items: [], next_cursor: null },
    "/ai/backgrounds": { available: false, daily_limit: 5, moods: [] },
  };
  vi.stubGlobal("fetch", async (input: Request | string, init?: RequestInit) => {
    const request = typeof input === "string" ? new Request(new URL(input, location.origin), init) : input;
    const path = new URL(request.url).pathname.replace("/api/v1", "");
    if (path === "/render/preview") {
      previews.push((await request.json()) as Record<string, unknown>);
      return new Response("png", { status: previewStatus });
    }
    if (path === "/ads/7" && request.method === "PATCH") return Response.json({ ...ad, updated_at: "v2" });
    return path in answers ? Response.json(answers[path]) : Response.json({}, { status: 404 });
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
  history.replaceState(null, "", "/");
});

const shown = () => screen.queryByTestId("ad-picture")?.getAttribute("src") ?? null;

async function openAd() {
  render(
    <QueryClientProvider client={queryClient}>
      <Create />
    </QueryClientProvider>,
  );
  await screen.findByTestId("piece-headline");
}

describe("the picture on the create page", () => {
  it("[UT-WEB-021] shows the saved picture first, and the server's preview after a change", async () => {
    await openAd();
    expect(shown()).toMatch(/\/ads\/7\/image\?v=v1$/);
    expect(previews).toEqual([]); // opening an ad costs no drawing

    fireEvent.change(screen.getByTestId("field-headline"), { target: { value: "Fresh oil" } });
    await waitFor(() => {
      expect(shown()).toBe("blob:preview-1");
    });

    expect(previews).toHaveLength(1);
    expect(previews[0]).toMatchObject({ ad_id: 7, size: "fb", template: "cream", headline: "Fresh oil" });
    expect(previews[0]).not.toHaveProperty("price");
  });

  it("[UT-WEB-021] puts a handle over each piece where the spec says", async () => {
    await openAd();
    const { headline } = testSpec.archetypes[0].layouts.fb;
    expect(screen.getByTestId("piece-headline")).toHaveStyle({
      left: `${String(headline.x)}%`,
      top: `${String(headline.y)}%`,
      width: `${String(headline.w)}%`,
    });
  });

  it("[UT-WEB-021] warns about Bangla letters on the ad, not about those in the description, which is no part of it", async () => {
    await openAd();
    fireEvent.change(screen.getByTestId("field-desc"), { target: { value: "খাঁটি তেল" } });
    expect(screen.queryByText(/empty boxes/)).toBeNull();
    fireEvent.change(screen.getByTestId("field-headline"), { target: { value: "খাঁটি তেল" } });
    expect(screen.getByText(/empty boxes/)).toBeInTheDocument();
  });

  it("[UT-WEB-021] never stretches a picture of another size", async () => {
    await openAd();
    act(() => {
      screen.getByRole("button", { name: "Square" }).click();
    });
    expect(shown()).toBeNull();
    await waitFor(() => {
      expect(shown()).toBe("blob:preview-1");
    });
    expect(previews[0]).toMatchObject({ size: "ig" });
  });

  it("[UT-WEB-021] goes back to the saved picture when a preview is refused", async () => {
    previewStatus = 429;
    await openAd();
    fireEvent.change(screen.getByTestId("field-headline"), { target: { value: "Fresh oil" } });
    await waitFor(() => {
      expect(previews).toHaveLength(1);
    });
    await waitFor(
      () => {
        expect(shown()).toMatch(/\/ads\/7\/image\?v=v2$/);
      },
      { timeout: 3000 },
    ); // once it is saved
  });
});
