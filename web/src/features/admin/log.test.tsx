import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { longest } from "@/shared/testing/contract";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { ActivityPage } from "./routes/ActivityPage";
import { MessagesPage } from "./routes/MessagesPage";
import { ReportsPage } from "./routes/ReportsPage";
import { messageSchema } from "./schemas";
import { daysAgo, event, numbered, REPORT, RINA, RINA_DETAIL, watchQueries } from "./testing/records";

const ACTIVITY = "/admin/activity";
const MESSAGES = "/admin/notifications";
const REPORTS = "/admin/reports";
const sentPage = (items: object[], next_cursor: string | null = null): Answer => [200, { items, next_cursor }];
const reports = (open: number, items: object[], next_cursor: string | null = null): Answer => [
  200,
  { open, items, next_cursor },
];

beforeEach(() => {
  queryClient.clear();
  setLang("en");
  URL.createObjectURL = vi.fn(() => "blob:file");
  URL.revokeObjectURL = vi.fn();
});

describe("the activity log", () => {
  it("[UT-WEB-035] says who did what, and which admin did it to them", async () => {
    const boss = { id: 1, display_name: "Boss", email: "boss@example.com", is_demo: false };
    fakeApi({
      "GET /admin/activity": [
        numbered([
          event(3, "admin_suspended", { detail: "Misleading ads", actor: boss }),
          event(2, "login_failed", { user: null }),
          event(1, "something_new"),
        ]),
      ],
    });
    await renderPage(ActivityPage, ACTIVITY, ACTIVITY);
    const lines = await screen.findAllByTestId("event");
    expect(lines[0]).toHaveTextContent("Rina AkterAccount suspended – Misleading ads (by Boss)");
    expect(lines[1]).toHaveTextContent("Unknown visitorTried to sign in (wrong password)");
    expect(lines[2]).toHaveTextContent("something new"); // an event that has no words here yet
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-035] filters by period, kind and person, and downloads the same lines", async () => {
    fakeApi({
      "GET /admin/activity": [numbered([event(1, "login")], 30)],
      "GET /admin/users/3": [[200, RINA_DETAIL]],
      "GET /admin/export/activity.csv": [[200, "id,event"]],
    });
    const asked = watchQueries("/admin/activity");
    const exported = watchQueries("/admin/export/activity.csv");
    await renderPage(ActivityPage, `${ACTIVITY}?period=7d&user_id=3`, ACTIVITY);
    await waitFor(() => {
      expect(screen.getByTestId("only-user")).toHaveTextContent("Showing: Rina Akter");
    });
    expect(asked).toEqual([{ period: "7d", group: "all", user_id: "3", page: "1", per_page: "25" }]);
    expect(screen.getByRole("link", { name: "Show everyone" })).toHaveAttribute("href", `${ACTIVITY}?period=7d`);
    expect(screen.getByTestId("period-all")).toHaveAttribute("href", `${ACTIVITY}?user_id=3`);
    expect(screen.getByTestId("page-after")).toHaveAttribute("href", `${ACTIVITY}?period=7d&user_id=3&page=2`);

    await userEvent.selectOptions(screen.getByLabelText("Kind of event"), "Sign-ins");
    await waitFor(() => {
      expect(asked.at(-1)).toMatchObject({ period: "7d", group: "signin", user_id: "3" });
    });
    await userEvent.click(screen.getByTestId("export-activity"));
    expect(await screen.findByText("The file is saved on your device.")).toBeInTheDocument();
    expect(exported).toEqual([{ period: "7d", group: "signin", user_id: "3" }]);
  });

  it("[UT-WEB-035] says so when nothing matches", async () => {
    fakeApi({ "GET /admin/activity": [numbered([])] });
    await renderPage(ActivityPage, ACTIVITY, ACTIVITY);
    expect(await screen.findByText("No activity yet.")).toBeInTheDocument();
  });
});

describe("messages to users", () => {
  const send = () => userEvent.click(screen.getByTestId("message-send"));

  it("[UT-WEB-003] sends to everyone, clears the form and lists the message", async () => {
    const calls = fakeApi({
      "GET /admin/notifications/sent": [sentPage([]), sentPage([{ at: daysAgo(0), detail: "everyone: Maintenance" }])],
      "POST /admin/notifications": [[201, { sent: 4 }]],
    });
    await renderPage(MessagesPage, MESSAGES, MESSAGES);
    expect(await screen.findByText("Nothing sent yet.")).toBeInTheDocument();
    await userEvent.type(screen.getByTestId("message-title"), "Maintenance");
    expect(await accessibilityProblems()).toEqual([]);
    await send();
    expect(await screen.findByText("Sent to 4 people.")).toBeInTheDocument();
    expect(calls).toContainEqual({
      call: "POST /admin/notifications",
      body: { user_id: null, title: "Maintenance", body: "" },
    });
    expect(screen.getByTestId("message-title")).toHaveValue("");
    expect(await screen.findByText("everyone: Maintenance")).toBeInTheDocument();
  });

  it("[UT-WEB-003] finds one person by email and says so when nobody has it", async () => {
    const calls = fakeApi({
      "GET /admin/notifications/sent": [sentPage([])],
      "GET /admin/users": [numbered([{ ...RINA, email: "not-rina@example.com" }]), numbered([RINA])],
      "POST /admin/notifications": [[201, { sent: 1 }]],
    });
    await renderPage(MessagesPage, MESSAGES, MESSAGES);
    await userEvent.click(screen.getByLabelText("One person"));
    await userEvent.type(screen.getByTestId("message-title"), "Hi");
    await send();
    expect(await screen.findByText("Type the person's email address.")).toBeInTheDocument();
    await userEvent.type(screen.getByTestId("message-email"), "Rina@Example.com");
    await send();
    expect(await screen.findByText("No user has that email address.")).toBeInTheDocument();
    expect(calls.some(({ call }) => call.startsWith("POST"))).toBe(false);
    await send();
    expect(await screen.findByText("Sent to 1 people.")).toBeInTheDocument();
    expect(calls).toContainEqual({ call: "POST /admin/notifications", body: { user_id: 3, title: "Hi", body: "" } });
  });

  it("[UT-WEB-003] asks for a title before sending", async () => {
    const calls = fakeApi({ "GET /admin/notifications/sent": [sentPage([])] });
    await renderPage(MessagesPage, MESSAGES, MESSAGES);
    await send();
    expect(await screen.findByText("Write a title first.")).toBeInTheDocument();
    expect(calls.some(({ call }) => call.startsWith("POST"))).toBe(false);
  });

  it("[UT-WEB-035] keeps the message when the server refuses it", async () => {
    fakeApi({
      "GET /admin/notifications/sent": [
        sentPage([{ at: daysAgo(1), detail: "everyone: One" }], "next"),
        sentPage([{ at: daysAgo(2), detail: "everyone: Two" }]),
      ],
      "POST /admin/notifications": [[409, refusal("conflict", "Not now.")]],
    });
    await renderPage(MessagesPage, MESSAGES, MESSAGES);
    await userEvent.click(await screen.findByRole("button", { name: "Show more" }));
    expect(await screen.findByText("everyone: Two")).toBeInTheDocument();
    await userEvent.type(screen.getByTestId("message-title"), "Hi");
    await send();
    expect(await screen.findByText("Not now.")).toBeInTheDocument();
    expect(screen.getByTestId("message-title")).toHaveValue("Hi");
  });

  it("[UT-WEB-035] has the limits of the API", () => {
    const title = longest("NotificationSend", "title") ?? 0;
    const body = longest("NotificationSend", "body") ?? 0;
    const fits = (t: number, b: number) =>
      messageSchema.safeParse({ audience: "everyone", email: "", title: "a".repeat(t), body: "a".repeat(b) }).success;
    expect([fits(title, body), fits(title + 1, 0), fits(1, body + 1)]).toEqual([true, false, false]);
  });
});

describe("problem reports", () => {
  it("[UT-WEB-003] lists the reports as text and closes one with an answer", async () => {
    const calls = fakeApi({
      "GET /admin/reports": [reports(1, [REPORT]), reports(0, [])],
      "POST /admin/reports/7/resolve": [[200, { ...REPORT, status: "resolved" }]],
    });
    await renderPage(ReportsPage, REPORTS, REPORTS);
    expect(await screen.findAllByTestId("report")).toHaveLength(1);
    expect(screen.getByText("Download does nothing <b>x</b>")).toBeInTheDocument(); // text, never markup
    expect(screen.getByRole("option", { name: "Open (1)" })).toBeInTheDocument();
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.type(screen.getByTestId("report-reply"), " Fixed ");
    await userEvent.click(screen.getByTestId("report-resolve"));
    expect(await screen.findByText("Report closed.")).toBeInTheDocument();
    expect(calls).toContainEqual({ call: "POST /admin/reports/7/resolve", body: { reply: "Fixed" } });
    expect(await screen.findByText("No reports here.")).toBeInTheDocument();
  });

  it("[UT-WEB-035] shows the answered ones when asked, also of a deleted account", async () => {
    const closed = { ...REPORT, status: "resolved", user_id: null, email: null, display_name: null };
    fakeApi({ "GET /admin/reports": [reports(0, [closed]), reports(0, [{ ...closed, reply: "Fixed" }])] });
    const asked = watchQueries("/admin/reports");
    await renderPage(ReportsPage, `${REPORTS}?show=resolved`, REPORTS);
    expect(await screen.findByTestId("report")).toHaveTextContent("Deleted account");
    expect(screen.getByTestId("report")).toHaveTextContent("Closed without a message.");
    await userEvent.selectOptions(screen.getByTestId("reports-filter"), "All");
    expect(await screen.findByText("Fixed")).toBeInTheDocument();
    expect(asked.map(({ status }) => status)).toEqual(["resolved", "all"]);
  });

  it("[UT-WEB-003] says so when there is nothing to show", async () => {
    fakeApi({ "GET /admin/reports": [reports(0, [])] });
    await renderPage(ReportsPage, REPORTS, REPORTS);
    expect(await screen.findByText("No reports here.")).toBeInTheDocument();
  });

  it("[UT-WEB-035] keeps the answer when the server refuses it", async () => {
    fakeApi({
      "GET /admin/reports": [reports(1, [REPORT])],
      "POST /admin/reports/7/resolve": [[404, refusal("not_found", "Report not found.")]],
    });
    await renderPage(ReportsPage, REPORTS, REPORTS);
    await userEvent.type(await screen.findByTestId("report-reply"), "Fixed");
    await userEvent.click(screen.getByTestId("report-resolve"));
    expect(await screen.findByText("Report not found.")).toBeInTheDocument();
    expect(screen.getByTestId("report-reply")).toHaveValue("Fixed");
  });
});
