import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ReportIssue } from "./ReportIssue";

afterEach(() => vi.unstubAllGlobals());

describe("report a problem", () => {
  it("[UT-WEB-046, UT-WEB-003] opens a form, asks for a few words, sends the report and says thank you", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ id: 1 }), { status: 201 }));
    vi.stubGlobal("fetch", fetchMock);
    render(<ReportIssue />);
    expect(screen.queryByTestId("report-text")).toBeNull();
    fireEvent.click(screen.getByTestId("report-open"));
    fireEvent.click(screen.getByTestId("report-send"));
    expect(screen.getByTestId("report-error").textContent).toBe("Please write a few words about the problem.");
    expect(fetchMock).not.toHaveBeenCalled();
    fireEvent.change(screen.getByTestId("report-text"), { target: { value: "  The download button does nothing  " } });
    fireEvent.click(screen.getByTestId("report-send"));
    await waitFor(() => {
      expect(screen.getByTestId("report-thanks").textContent).toContain("Our answer will appear under your bell.");
    });
    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toContain("/reports");
    expect(JSON.parse(init.body as string)).toEqual({ message: "The download button does nothing", page: "create" });
  });

  it("[UT-WEB-046, UT-WEB-003] shows the server's reason when the report is refused", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ error: { message: "Try again tomorrow." } }), { status: 429 })),
    );
    render(<ReportIssue />);
    fireEvent.click(screen.getByTestId("report-open"));
    fireEvent.change(screen.getByTestId("report-text"), { target: { value: "Something broke badly" } });
    fireEvent.click(screen.getByTestId("report-send"));
    await waitFor(() => {
      expect(screen.getByTestId("report-error").textContent).toBe("Try again tomorrow.");
    });
  });
});
