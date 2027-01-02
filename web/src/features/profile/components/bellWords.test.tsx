import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import i18n from "@/shared/i18n";

import { NotificationBell } from "./NotificationBell";

const NOTE = { kind: "message", created_at: "2026-12-20T10:00:00Z", read: false };
const NOTES = [
  {
    ...NOTE,
    id: 2,
    title: "We looked at your problem report",
    body: "Thank you. We have looked into it.",
    title_words: { code: "notice.report_looked_at", values: {} },
    body_words: { code: "notice.report_thanks", values: {} },
  },
  { ...NOTE, id: 1, title: "Eid hours", body: "Closed on Friday", title_words: null, body_words: null },
];

beforeEach(async () => {
  await i18n.changeLanguage("bn");
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ unread: 2, items: NOTES }), { status: 200 })),
  );
});
afterEach(async () => {
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

it("says the site's own messages in Bangla and leaves an admin's as written", async () => {
  render(<NotificationBell poll={600000} />);
  await screen.findByTestId("bell-count");
  fireEvent.click(screen.getByTestId("bell"));

  expect(screen.getByText("আপনার জানানো সমস্যাটি আমরা দেখেছি")).toBeInTheDocument();
  expect(screen.getByText("ধন্যবাদ। আমরা বিষয়টি দেখেছি।")).toBeInTheDocument();
  expect(screen.getByText("Eid hours")).toBeInTheDocument();
  expect(screen.getByText("Closed on Friday")).toBeInTheDocument();
});
