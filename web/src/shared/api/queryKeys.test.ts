import { QueryClient } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";

import { queryKeys } from "./queryKeys";

describe("query keys", () => {
  it("[UT-WEB-010] refreshes the lists and records of one kind, and nothing else", async () => {
    const cache = new QueryClient();
    const list = queryKeys.brands.list({ archived: true });
    const detail = queryKeys.brands.detail(3);
    const other = queryKeys.products.detail(3);
    for (const key of [list, detail, other]) cache.setQueryData(key, "data");

    await cache.invalidateQueries({ queryKey: queryKeys.brands.all });

    expect([list, detail, other].map((key) => cache.getQueryState(key)?.isInvalidated)).toEqual([true, true, false]);
  });

  it("[UT-WEB-010] keeps lists with other filters apart", () => {
    expect(queryKeys.ads.list({ status: "draft" })).not.toEqual(queryKeys.ads.list());
  });
});
