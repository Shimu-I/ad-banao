/** axe on the profile, the bell and the delete warnings, in both languages (SEC-A11Y-001). */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { renderPage } from "@/shared/testing/renderPage";

import { NotificationBell } from "../components/NotificationBell";
import { Profile } from "./Profile";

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

describe("the profile for everyone", () => {
  it("[SEC-A11Y-001] the page and the delete warnings have no problems, in either language", async () => {
    await renderPage(Profile);
    await screen.findByText("Signed in as rina@example.com");
    expect(await accessibilityProblems()).toEqual([]);
    act(() => {
      setLang("bn");
    });
    await screen.findByRole("heading", { level: 1, name: "আপনার প্রোফাইল" });
    fireEvent.click(screen.getByTestId("delete-open"));
    expect(screen.getByTestId("delete-warn").textContent).toContain("আপনার অ্যাকাউন্ট মুছবেন?");
    fireEvent.click(screen.getByTestId("delete-continue"));
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[SEC-A11Y-001] the bell, its list and an open notice have none", async () => {
    render(<NotificationBell lang="bn" />);
    await screen.findByTestId("bell-count");
    expect(screen.getByTestId("bell").getAttribute("aria-label")).toContain("1");
    fireEvent.click(screen.getByTestId("bell"));
    expect(await accessibilityProblems()).toEqual([]);
    fireEvent.click(screen.getByText("Read this"));
    expect(await accessibilityProblems()).toEqual([]);
  });
});
