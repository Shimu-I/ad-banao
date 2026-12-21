import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AdminReports } from "./AdminReports";

const t = (key: string, vars?: Record<string, string>) => key + (vars ? " " + Object.values(vars).join(",") : "");
const ONE = {
  id: 7,
  email: "ria@example.com",
  display_name: "Ria",
  message: "Download does nothing <b>x</b>",
  page: "create",
  status: "open",
  reply: null,
  created_at: "2026-12-20T10:00:00Z",
};

describe("admin: problem reports", () => {
  it("[UT-WEB-003] lists the reports as text and closes one with an answer", async () => {
    const api = vi.fn(async (method: string, path: string) =>
      method === "GET" ? { open: 1, items: [ONE] } : { ...ONE, status: "resolved" },
    );
    const toast = vi.fn();
    render(<AdminReports api={api as never} t={t} toast={toast} ago={(s) => s} active />);
    await waitFor(() => expect(screen.getAllByTestId("report").length).toBe(1));
    expect(screen.getByText("Download does nothing <b>x</b>")).toBeTruthy(); // text, never markup
    fireEvent.change(screen.getByPlaceholderText("r.reply"), { target: { value: " Fixed " } });
    fireEvent.click(screen.getByTestId("report-resolve"));
    await waitFor(() => expect(toast).toHaveBeenCalledWith("r.done"));
    expect(api).toHaveBeenCalledWith("POST", "/admin/reports/7/resolve", { reply: "Fixed" });
  });

  it("[UT-WEB-003] says so when there is nothing to show", async () => {
    const api = vi.fn(async () => ({ open: 0, items: [] }));
    render(<AdminReports api={api as never} t={t} toast={vi.fn()} ago={(s) => s} active />);
    await waitFor(() => expect(screen.getByTestId("reports-empty")).toBeTruthy());
  });
});
