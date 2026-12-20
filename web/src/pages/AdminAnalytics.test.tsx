import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AdminAnalytics, localHours, type AnalyticsData } from "./AdminAnalytics";

const t = (key: string, vars?: Record<string, string>) =>
  key +
  (vars
    ? " " +
      Object.entries(vars)
        .map(([k, v]) => `${k}=${v}`)
        .join(" ")
    : "");
const nf = (n: number) => String(n);

const DATA: AnalyticsData = {
  start: "2026-12-14",
  end: "2026-12-20",
  total_users: 10,
  active_accounts: 9,
  suspended_accounts: 1,
  admins: 1,
  total_ads: 24,
  ads_in_period: 6,
  creators: 4,
  users_without_ads: 6,
  avg_ads_per_creator: 6,
  dau: 2,
  wau: 5,
  mau: 8,
  new_active: 1,
  returning_active: 4,
  levels: { power: 1, regular: 3, signed_in_only: 1, inactive: 5 },
  ads_per_day: [],
  feature_use: [
    { event_type: "ad_created", count: 6 },
    { event_type: "copy_generated", count: 3 },
  ],
  by_hour: Array.from({ length: 24 }, (_, hour) => ({ hour, count: hour === 4 ? 7 : 0 })),
  top_creators: [{ user: { id: 3, display_name: "Rina" }, ads: 4 }],
};

describe("AdminAnalytics", () => {
  it("[UT-WEB-003] moves UTC hours into the admin's time zone", () => {
    const dhaka = localHours(DATA.by_hour, -360); // UTC+6
    expect(dhaka[10]).toBe(7);
    expect(dhaka.reduce((a, b) => a + b, 0)).toBe(7);
    expect(localHours([{ hour: 23, count: 2 }], -60)[0]).toBe(2); // wraps past midnight
  });

  it("[UT-WEB-003] shows the database numbers it is given", () => {
    render(<AdminAnalytics a={DATA} t={t} nf={nf} adsChart={<div />} tzOffset={-360} />);
    expect(screen.getByTestId("an-total-ads").textContent).toContain("24");
    expect(screen.getByText("an.inPeriod n=6")).toBeTruthy();
    expect(screen.getByText("an.creators n=4")).toBeTruthy();
    expect(screen.getByText("an.stick n=25")).toBeTruthy(); // 2 of 8 monthly users are here today
    expect(screen.getByText("an.peak h=10:00")).toBeTruthy();
    expect(screen.getByText("f.ad_created")).toBeTruthy();
    expect(screen.getByText("Rina")).toBeTruthy();
    expect(screen.getByText("an.newRet a=1 b=4")).toBeTruthy();
  });

  it("[UT-WEB-003] says so when no ads were made and nobody was active", () => {
    const quiet = { ...DATA, top_creators: [], by_hour: DATA.by_hour.map((h) => ({ ...h, count: 0 })) };
    render(<AdminAnalytics a={quiet} t={t} nf={nf} adsChart={<div />} />);
    expect(screen.getByText("an.noCreators")).toBeTruthy();
    expect(screen.getByText("noData")).toBeTruthy();
  });
});
