import { describe, expect, it, vi } from "vitest";

import { allPages, type Page } from "./pages";

describe("a list that comes in pages", () => {
  it("[API-AD-009] follows the cursor to the last page and keeps the order", async () => {
    const load = vi.fn(async (path: string): Promise<Page<number>> =>
      path.includes("cursor=") ? { items: [3], next_cursor: null } : { items: [1, 2], next_cursor: "a/b" },
    );
    await expect(allPages(load, "/products?brand_id=7")).resolves.toEqual([1, 2, 3]);
    expect(load.mock.calls.map(([path]) => path)).toEqual([
      "/products?brand_id=7&limit=200",
      "/products?brand_id=7&limit=200&cursor=a%2Fb",
    ]);
  });

  it("[API-AD-009] stops when a server never ends the list", async () => {
    const load = vi.fn(async (): Promise<Page<number>> => ({ items: [1], next_cursor: "again" }));
    await expect(allPages(load, "/ads")).resolves.toHaveLength(50);
  });

  it("[API-AD-009] passes a failed page on instead of showing half a list", async () => {
    const load = vi
      .fn<(path: string) => Promise<Page<number>>>()
      .mockResolvedValueOnce({ items: [1], next_cursor: "x" })
      .mockRejectedValueOnce(new Error("down"));
    await expect(allPages(load, "/ads")).rejects.toThrow("down");
  });
});
