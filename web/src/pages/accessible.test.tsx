/** axe on the pages and parts that are still in the old folders, in both languages (SEC-A11Y-001). */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { NotFound } from "@/app/Layout";
import { ErrorScreen } from "@/app/ErrorScreen";
import { ReportIssue } from "@/components/ReportIssue";
import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { Privacy } from "./Privacy";
import { Profile } from "./Profile";
import { Terms } from "./Terms";

const person = { id: 1, email: "rina@example.com", display_name: "Rina", language: "en", role: "admin" };
const note = { id: 1, title: "Hello", body: "Read this", kind: "message", created_at: "2026-12-28T00:00:00Z" };

beforeEach(() => {
  vi.stubGlobal("fetch", async (input: Request | string) => {
    const { pathname } = new URL(typeof input === "string" ? input : input.url, location.origin);
    if (pathname.endsWith("/users/me")) return Response.json(person);
    return Response.json({ unread: 1, items: [{ ...note, read: false }] });
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  document.getElementById("delete-account-root")?.remove();
  queryClient.clear();
  setLang("en");
});

const PAGES = {
  Terms: <Terms />,
  Privacy: <Privacy />,
  "not found": <NotFound />,
  "something failed": <ErrorScreen error={new Error("x")} />,
};

describe("the old pages for everyone", () => {
  it.each(Object.entries(PAGES))("[SEC-A11Y-001] %s has no accessibility problems", async (_name, page) => {
    render(page);
    expect(await accessibilityProblems()).toEqual([]);
    act(() => setLang("bn"));
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[SEC-A11Y-001] the profile, its bell and the delete warning have none, in either language", async () => {
    render(<Profile />);
    await screen.findByText("Signed in as rina@example.com");
    expect((await screen.findByTestId("bell")).getAttribute("aria-label")).toBe("Notifications, 1 unread");
    fireEvent.click(screen.getByTestId("bell"));
    expect(await accessibilityProblems()).toEqual([]);
    fireEvent.click(screen.getByTestId("lang-toggle"));
    await screen.findByRole("heading", { level: 1, name: "আপনার প্রোফাইল" });
    fireEvent.click(screen.getByTestId("delete-open"));
    expect(screen.getByTestId("delete-warn").textContent).toContain("আপনার অ্যাকাউন্ট মুছবেন?");
    fireEvent.click(screen.getByTestId("delete-continue"));
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[SEC-A11Y-001] the problem report has none", async () => {
    render(<ReportIssue lang="bn" />);
    fireEvent.click(screen.getByTestId("report-open"));
    expect(await accessibilityProblems()).toEqual([]);
  });
});
