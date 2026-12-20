import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AdminContent } from "./AdminContent";

const t = (key: string, vars?: Record<string, string>) =>
  key +
  (vars
    ? " " +
      Object.entries(vars)
        .map(([k, v]) => `${k}=${v}`)
        .join(" ")
    : "");
const ago = (iso: string) => iso;

const MADE = {
  ads: [
    {
      id: 7,
      product_name: "Mango pickle",
      headline: "Fresh and tangy",
      language: "en",
      status: "approved",
      approved: true,
      has_picture: true,
      updated_at: "2026-12-20T10:00:00Z",
    },
  ],
  products: [
    {
      id: 3,
      name: "Mango pickle",
      brand_name: "Rina Foods",
      is_archived: false,
      has_photo: false,
      created_at: "2026-12-19T10:00:00Z",
    },
  ],
  brands: [{ id: 1, name: "Rina Foods", is_archived: true, has_logo: true, created_at: "2026-12-18T10:00:00Z" }],
  ad_total: 120,
  product_total: 1,
  brand_total: 1,
};

describe("admin: what a user made", () => {
  it("[UT-WEB-003] lists ads, products and brands, links the ad picture and says when more exist", async () => {
    const asked: string[] = [];
    render(
      <AdminContent
        userId={5}
        apiBase="/api/v1"
        t={t}
        ago={ago}
        load={async (path) => {
          asked.push(path);
          return MADE;
        }}
      />,
    );
    await waitFor(() => expect(screen.getByTestId("user-ads")).toBeTruthy());
    expect(asked).toEqual(["/admin/users/5/content"]);
    expect(screen.getByText("Fresh and tangy")).toBeTruthy();
    expect(screen.getByTestId("user-products").textContent).toContain("Rina Foods");
    expect(screen.getByTestId("user-brands").textContent).toContain("p.archived");
    const pic = screen.getByRole("img") as HTMLImageElement;
    expect(pic.getAttribute("src")).toBe("/api/v1/admin/ads/7/image");
    expect(screen.getByText(/p\.more n=1 total=120/)).toBeTruthy();
  });

  it("[UT-WEB-003] says so when the list cannot be loaded", async () => {
    render(
      <AdminContent
        userId={5}
        apiBase="/api/v1"
        t={t}
        ago={ago}
        load={async () => {
          throw new Error("down");
        }}
      />,
    );
    await waitFor(() => expect(screen.getByText("p.madeFail")).toBeTruthy());
  });
});
