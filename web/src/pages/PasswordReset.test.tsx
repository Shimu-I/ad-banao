import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ForgotPassword, ResetPassword } from "./PasswordReset";

afterEach(() => vi.unstubAllGlobals());

function stubFetch(status: number, body: unknown) {
  const fn = vi.fn(async () => new Response(status === 204 ? null : JSON.stringify(body), { status }));
  vi.stubGlobal("fetch", fn);
  return fn;
}

describe("forgot password", () => {
  it("[UT-WEB-003] sends the address, then asks the person to check the inbox", async () => {
    const fetchMock = stubFetch(202, { detail: "If that address has an account, a link is on its way." });
    render(<ForgotPassword />);
    const send = screen.getByTestId("forgot-submit") as HTMLButtonElement;
    expect(send.disabled).toBe(true); // no address yet
    fireEvent.change(screen.getByTestId("forgot-email"), { target: { value: " me@example.com " } });
    fireEvent.click(send);
    await waitFor(() => expect(screen.getByTestId("forgot-sent")).toBeTruthy());
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Check your inbox");
    expect(String((fetchMock.mock.calls[0] as unknown[])[0])).toContain("/auth/password/forgot");
    expect(JSON.parse(String(((fetchMock.mock.calls[0] as unknown[])[1] as RequestInit).body))).toEqual({
      email: "me@example.com",
    });
    fireEvent.click(screen.getByRole("button", { name: "Use a different email" }));
    expect(screen.getByTestId("forgot-email")).toBeTruthy();
  });
});

describe("reset password", () => {
  it("[UT-WEB-003] checks the length, can show the password, and confirms when saved", async () => {
    window.history.pushState({}, "", "/next/reset?token=abc");
    const fetchMock = stubFetch(204, null);
    render(<ResetPassword />);
    const box = screen.getByTestId("reset-password") as HTMLInputElement;
    expect(box.type).toBe("password");
    fireEvent.click(screen.getByRole("button", { name: "Show" }));
    expect(box.type).toBe("text");
    fireEvent.change(box, { target: { value: "short" } });
    fireEvent.click(screen.getByTestId("reset-submit"));
    expect(screen.getByTestId("reset-error").textContent).toBe("Use at least 8 characters.");
    expect(fetchMock).not.toHaveBeenCalled();
    fireEvent.change(box, { target: { value: "a-long-new-password" } });
    fireEvent.click(screen.getByTestId("reset-submit"));
    await waitFor(() => expect(screen.getByTestId("reset-done")).toBeTruthy());
    expect(screen.getByTestId("reset-signin").getAttribute("href")).toBe("/next/#signin");
  });
});
