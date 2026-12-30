import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { NotificationBell } from "./NotificationBell";

const NOTES = [
  {
    id: 2,
    title: "Welcome <b>back</b>",
    body: "Read this",
    kind: "message",
    created_at: "2026-12-20T10:00:00Z",
    read: false,
  },
  { id: 1, title: "Older", body: "", kind: "message", created_at: "2026-12-19T10:00:00Z", read: false },
];

function stubServer() {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push(`${init?.method ?? "GET"} ${url.replace(/^.*\/api\/v1/, "")}`);
      if ((init?.method ?? "GET") === "GET") {
        return new Response(JSON.stringify({ unread: 2, items: NOTES }), { status: 200 });
      }
      return new Response(null, { status: 204 });
    }),
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe("the notification bell", () => {
  it("[UT-WEB-045, UT-WEB-003] shows the unread count, lists the messages with an icon, as plain text and marks one read", async () => {
    const calls = stubServer();
    render(<NotificationBell poll={600000} />);
    await waitFor(() => {
      expect(screen.getByTestId("bell-count").textContent).toBe("2");
    });
    fireEvent.click(screen.getByTestId("bell"));
    expect(screen.getByText("Welcome <b>back</b>")).toBeTruthy(); // shown as text, never as markup
    fireEvent.click(screen.getByText("Welcome <b>back</b>"));
    await waitFor(() => {
      expect(screen.getByTestId("bell-count").textContent).toBe("1");
    });
    expect(calls).toContain("POST /notifications/2/read");
  });

  it("[UT-WEB-045, UT-WEB-003] opens the whole announcement in an overlay and closes it", async () => {
    stubServer();
    render(<NotificationBell poll={600000} />);
    await waitFor(() => {
      expect(screen.getByTestId("bell-count")).toBeTruthy();
    });
    fireEvent.click(screen.getByTestId("bell"));
    expect(screen.queryByTestId("note-full")).toBeNull();
    fireEvent.click(screen.getByText("Read this")); // the short preview
    const full = screen.getByTestId("note-full");
    expect(full.textContent).toContain("Welcome <b>back</b>");
    expect(full.textContent).toContain("Read this");
    fireEvent.click(screen.getByTestId("note-close"));
    expect(screen.queryByTestId("note-full")).toBeNull();
  });

  it("[UT-WEB-045, UT-WEB-003] marks everything read and hides the count", async () => {
    const calls = stubServer();
    render(<NotificationBell lang="bn" poll={600000} />);
    await waitFor(() => {
      expect(screen.getByTestId("bell-count")).toBeTruthy();
    });
    fireEvent.click(screen.getByTestId("bell"));
    fireEvent.click(screen.getByText("সব পড়া হয়েছে"));
    await waitFor(() => {
      expect(screen.queryByTestId("bell-count")).toBeNull();
    });
    expect(calls).toContain("POST /notifications/read-all");
  });

  it("[UT-WEB-045, UT-WEB-003] stays quiet when the server cannot be reached", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new Error("offline");
      }),
    );
    render(<NotificationBell poll={600000} />);
    fireEvent.click(screen.getByTestId("bell"));
    expect(screen.getByText("No notifications yet.")).toBeTruthy();
  });
});
