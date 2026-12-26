import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { AdminNotify } from "./AdminNotify";

const t = (key: string, vars?: Record<string, string>) => key + (vars ? " " + Object.values(vars).join(",") : "");

function setup(handler: (method: string, path: string, body?: unknown) => unknown) {
  const toast = vi.fn();
  const api = vi.fn(async (method: string, path: string, body?: unknown) => handler(method, path, body));
  render(<AdminNotify api={api as never} t={t} toast={toast} ago={(s) => s} active />);
  return { api, toast };
}

describe("admin: send a notification", () => {
  it("[UT-WEB-003] sends to everyone and clears the form", async () => {
    const { api, toast } = setup((method, path) =>
      method === "POST" ? { sent: 4 } : path.endsWith("/sent") ? { items: [], next_cursor: null } : null,
    );
    fireEvent.change(screen.getByTestId("notify-title"), { target: { value: "Maintenance" } });
    fireEvent.click(screen.getByTestId("notify-send"));
    await waitFor(() => expect(toast).toHaveBeenCalledWith("n.sentTo 4"));
    expect(api).toHaveBeenCalledWith("POST", "/admin/notifications", { user_id: null, title: "Maintenance", body: "" });
    expect((screen.getByTestId("notify-title") as HTMLInputElement).value).toBe("");
  });

  it("[UT-WEB-003] finds one person by email and says so when nobody has it", async () => {
    const { api, toast } = setup((method, path) => {
      if (method === "POST") return { sent: 1 };
      if (path.startsWith("/admin/users")) {
        return { items: path.includes("known") ? [{ id: 9, email: "known@example.com", display_name: "K" }] : [] };
      }
      return { items: [], next_cursor: null };
    });
    fireEvent.click(screen.getByTestId("notify-one"));
    fireEvent.change(screen.getByTestId("notify-title"), { target: { value: "Hi" } });
    fireEvent.change(screen.getByTestId("notify-email"), { target: { value: "nobody@example.com" } });
    fireEvent.click(screen.getByTestId("notify-send"));
    await waitFor(() => expect(toast).toHaveBeenCalledWith("n.noUser", true));
    fireEvent.change(screen.getByTestId("notify-email"), { target: { value: "Known@Example.com" } });
    fireEvent.click(screen.getByTestId("notify-send"));
    await waitFor(() => expect(toast).toHaveBeenCalledWith("n.sentTo 1"));
    expect(api).toHaveBeenCalledWith("POST", "/admin/notifications", { user_id: 9, title: "Hi", body: "" });
  });

  it("[UT-WEB-003] asks for a title before sending", async () => {
    const { api, toast } = setup(() => ({ items: [], next_cursor: null }));
    fireEvent.click(screen.getByTestId("notify-send"));
    await waitFor(() => expect(toast).toHaveBeenCalledWith("n.needTitle", true));
    expect(api).not.toHaveBeenCalledWith("POST", expect.anything(), expect.anything());
  });
});
