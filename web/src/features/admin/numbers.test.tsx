import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { AnalyticsPage } from "./routes/AnalyticsPage";
import { OverviewPage } from "./routes/OverviewPage";
import { USE, watchQueries, WEEK } from "./testing/records";

const HOME = "/admin";
const ANALYTICS = "/admin/analytics";

beforeEach(() => {
  queryClient.clear();
  setLang("en");
});

describe("the overview", () => {
  const answers = { "GET /admin/overview": [[200, WEEK]], "GET /admin/analytics": [[200, USE]] } as Parameters<
    typeof fakeApi
  >[0];

  it("[UT-WEB-033] shows each number with its change, the suspended accounts and the top users", async () => {
    fakeApi(answers);
    await renderPage(OverviewPage, HOME, HOME);
    expect(await screen.findByTestId("stat-total_users")).toHaveTextContent("10+25% vs previous period");
    expect(screen.getByTestId("stat-new_signups")).toHaveTextContent("2-50%");
    expect(screen.getByTestId("stat-active_users")).toHaveTextContent("50% vs previous period");
    expect(screen.getByTestId("stat-sign_ins")).toHaveTextContent("9no earlier data");
    expect(await screen.findByTestId("stat-suspended")).toHaveTextContent("1of 10 accounts");
    expect(screen.getByText("Showing 14 Dec 2026 to 20 Dec 2026 (UTC days).")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Rina Akter" })).toHaveAttribute("href", "/admin/users/3");
    expect(screen.getByText("5 sign-ins • 11 actions")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Overview" })).toHaveAttribute("aria-current", "page");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-033] draws the counts per day, and lists them in a table when asked", async () => {
    fakeApi(answers);
    await renderPage(OverviewPage, HOME, HOME);
    expect(await screen.findByRole("img", { name: /^Sign-ups per day: .*16 Dec 2026 2, 17 Dec 2026 0/ })).toBeVisible();
    expect(screen.getByText("Nothing to show yet.")).toBeInTheDocument(); // nobody was active
    await userEvent.click(screen.getByRole("button", { name: "Show as a table" }));
    const table = within(screen.getByRole("table", { name: "Sign-ups per day" }));
    expect(table.getByRole("row", { name: "16 Dec 2026 2" })).toBeInTheDocument();
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-033] asks for the period in the address and offers the others", async () => {
    fakeApi(answers);
    const asked = watchQueries("/admin/overview");
    await renderPage(OverviewPage, `${HOME}?period=30d`, HOME);
    await screen.findByTestId("stat-total_users");
    expect(asked).toEqual([{ period: "30d" }]);
    expect(screen.getByTestId("period-30d")).toHaveAttribute("aria-current", "true");
    expect(screen.getByTestId("period-today")).toHaveAttribute("href", "/admin?period=today");
  });

  it("[UT-WEB-033] takes a first and a last day, and says what is wrong with them", async () => {
    fakeApi(answers);
    const asked = watchQueries("/admin/overview");
    await renderPage(OverviewPage, HOME, HOME);
    await userEvent.click(await screen.findByRole("button", { name: "Custom" }));
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-12-10" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-12-01" } });
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));
    expect(screen.getByText(/at most 366 days apart/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-12-12" } });
    await userEvent.click(screen.getByRole("button", { name: "Apply" }));
    await waitFor(() => {
      expect(asked.at(-1)).toEqual({ period: "custom", start: "2026-12-10", end: "2026-12-12" });
    });
    expect(screen.getByLabelText("From")).toHaveValue("2026-12-10");
  });

  it("[UT-WEB-033] speaks Bangla, numbers and days included", async () => {
    setLang("bn");
    fakeApi(answers);
    await renderPage(OverviewPage, HOME, HOME);
    expect(await screen.findByTestId("stat-total_users")).toHaveTextContent("১০");
    expect(screen.getByText(/১৪ ডিসে.* ২০২৬ থেকে/)).toBeInTheDocument();
  });

  it("[UT-WEB-033] offers another try when the numbers cannot be loaded", async () => {
    const no: [number, unknown] = [400, refusal("bad", "No")];
    fakeApi({ ...answers, "GET /admin/overview": [no, no, [200, { ...WEEK, top_users: [] }]] });
    await renderPage(OverviewPage, HOME, HOME);
    await userEvent.click(await screen.findByRole("button", { name: "Try again" }, { timeout: 4000 }));
    expect(await screen.findByText("No activity in this period.")).toBeInTheDocument();
  });
});

describe("the analytics", () => {
  it("[UT-WEB-033] names the hours in Bangla digits on the Bangla page", async () => {
    setLang("bn");
    vi.spyOn(Date.prototype, "getTimezoneOffset").mockReturnValue(-360);
    fakeApi({ "GET /admin/analytics": [[200, USE]] });
    await renderPage(AnalyticsPage, ANALYTICS, ANALYTICS);
    expect(await screen.findByText(/ব্যস্ত.*১০:০০$/)).toBeInTheDocument();
    expect(screen.queryByText(/10:00/)).toBeNull();
  });

  it("[UT-WEB-003] shows the database numbers it is given", async () => {
    vi.spyOn(Date.prototype, "getTimezoneOffset").mockReturnValue(-360);
    fakeApi({ "GET /admin/analytics": [[200, USE]] });
    const asked = watchQueries("/admin/analytics");
    await renderPage(AnalyticsPage, ANALYTICS, ANALYTICS);
    expect(await screen.findByTestId("stat-total-ads")).toHaveTextContent("24");
    expect(asked).toEqual([{ period: "30d" }]);
    expect(screen.getByText("6 in this period")).toBeInTheDocument();
    expect(screen.getByText("People who made an ad: 4")).toBeInTheDocument();
    expect(screen.getByText("25% of monthly users come back daily")).toBeInTheDocument(); // 2 of 8 are here today
    expect(screen.getByText("Busiest hour: 10:00")).toBeInTheDocument();
    expect(screen.getByText("Ads made")).toBeInTheDocument();
    expect(screen.getByText("Rina Akter")).toBeInTheDocument();
    expect(screen.getByText("1 new and 4 returning people were active.")).toBeInTheDocument();
    expect(await accessibilityProblems()).toEqual([]);
    vi.restoreAllMocks();
  });

  it("[UT-WEB-003] says so when no ads were made and nobody was active", async () => {
    const quiet = {
      ...USE,
      mau: 0,
      top_creators: [],
      ads_per_day: [],
      by_hour: USE.by_hour.map((hour) => ({ ...hour, count: 0 })),
    };
    fakeApi({ "GET /admin/analytics": [[200, quiet]] });
    await renderPage(AnalyticsPage, ANALYTICS, ANALYTICS);
    expect(await screen.findByText("No ads were made in this period.")).toBeInTheDocument();
    expect(screen.getAllByText("Nothing to show yet.")).toHaveLength(2);
    expect(screen.queryByText(/Busiest hour/)).toBeNull();
  });
});
