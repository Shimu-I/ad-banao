import { describe, expect, it } from "vitest";

import { activityFiltersOf, addressOf, isRange, periodOf, userFiltersOf } from "./address";
import { scaleTop } from "./components/ColumnChart";
import { formatAgo, localHours } from "./format";

const query = (text: string) => new URLSearchParams(text);

describe("the filters in an address", () => {
  it("[UT-WEB-033] come back as they were written", () => {
    const filters = {
      q: "a & b",
      status: "suspended",
      role: "admin",
      language: "bn",
      sort: "ads",
      direction: "asc",
      page: 3,
    } as const;
    expect(userFiltersOf(query(addressOf("users", filters).split("?")[1]))).toEqual(filters);
  });

  it("[UT-WEB-033] are left out when they change nothing", () => {
    expect(addressOf("users", userFiltersOf(query("")))).toBe("/admin/users");
    expect(addressOf("", { period: "7d" })).toBe("/admin?period=7d");
  });

  it("[UT-WEB-033] are ignored when they make no sense", () => {
    expect(userFiltersOf(query("status=x&role=toString&sort=password&direction=up&page=-2"))).toEqual(
      userFiltersOf(query("")),
    );
    expect(
      activityFiltersOf(query("group=x&user_id=abc&page=1.5&period=custom&start=2026-12-02&end=2026-12-01")),
    ).toEqual({ group: "all", user_id: undefined, page: 1, period: "all" });
    expect(periodOf(query("period=year"), "7d")).toEqual({ period: "7d" });
  });

  it("[UT-WEB-033] take a first and a last day at most 366 days apart", () => {
    expect(isRange("2026-12-01", "2026-12-01")).toBe(true);
    expect(isRange("2026-01-01", "2027-01-01")).toBe(true);
    expect(isRange("2026-01-01", "2027-01-02")).toBe(false);
    expect(isRange("2026-12-02", "2026-12-01")).toBe(false);
    expect(isRange("", "2026-12-01")).toBe(false);
  });
});

describe("numbers and times", () => {
  it("[UT-WEB-003] moves UTC hours into the admin's time zone", () => {
    const byHour = Array.from({ length: 24 }, (_, hour) => ({ hour, count: hour === 4 ? 7 : 0 }));
    const dhaka = localHours(byHour, -360); // UTC+6
    expect(dhaka[10]).toBe(7);
    expect(dhaka.reduce((a, b) => a + b, 0)).toBe(7);
    expect(localHours([{ hour: 23, count: 2 }], -60)[0]).toBe(2); // wraps past midnight
  });

  it("[UT-WEB-033] says how long ago something was, and after a week when", () => {
    const now = Date.parse("2026-12-20T12:00:00Z");
    const ago = (moment: string, lang = "en") => formatAgo(moment, lang, now);
    expect(ago("2026-12-20T11:59:30Z")).toBe("now");
    expect(ago("2026-12-20T11:55:00Z")).toBe("5 minutes ago");
    expect(ago("2026-12-20T09:00:00Z")).toBe("3 hours ago");
    expect(ago("2026-12-18T09:00:00Z")).toBe("2 days ago");
    expect(ago("2026-12-01T09:00:00Z")).toBe("1 Dec 2026");
    expect(ago("2026-12-20T12:00:05Z")).toBe("now"); // the server's clock may be a little ahead
    expect(ago("2026-12-20T11:55:00Z", "bn")).toContain("৫");
  });

  it("[UT-WEB-033] ends the scale of a chart at a round number", () => {
    expect([0, 5, 6, 11, 21, 51, 101, 1500].map(scaleTop)).toEqual([5, 5, 10, 20, 50, 100, 200, 2000]);
  });
});
