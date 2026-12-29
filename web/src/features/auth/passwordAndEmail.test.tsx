import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { accessibilityProblems } from "@/shared/testing/axe";

import { ForgotPassword } from "./routes/ForgotPassword";
import { ResetPassword } from "./routes/ResetPassword";
import { VerifyEmail } from "./routes/VerifyEmail";
import { knownUser, startSession, type User } from "./session";
import { fakeApi, refusal, renderPage } from "./testing/renderPage";

const click = (id: string) => userEvent.click(screen.getByTestId(id));

afterEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
  window.history.replaceState({}, "", "/");
});

describe("forgot password", () => {
  it("[UT-WEB-003] sends the address, then asks the person to check the inbox", async () => {
    const detail = "If that address has an account, a link is on its way.";
    const calls = fakeApi({ "POST /auth/password/forgot": [[202, { detail }]] });
    await renderPage(ForgotPassword);
    await click("forgot-submit");
    expect(screen.getByTestId("forgot-email")).toBeInvalid();
    expect(calls).toEqual([]); // no address yet
    await userEvent.type(screen.getByTestId("forgot-email"), " me@example.com ");
    await click("forgot-submit");
    expect(await screen.findByTestId("forgot-sent")).toHaveTextContent(detail);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Check your inbox");
    expect(calls[0].body).toEqual({ email: "me@example.com" });
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: "Use a different email" }));
    expect(screen.getByTestId("forgot-email")).toBeInTheDocument();
  });

  it("[UT-WEB-015] says when it could not be sent", async () => {
    fakeApi({ "POST /auth/password/forgot": [[503, refusal("unavailable", "upstream down")]] });
    await renderPage(ForgotPassword);
    await userEvent.type(screen.getByTestId("forgot-email"), "me@example.com{Enter}");
    expect(await screen.findByTestId("forgot-error")).toHaveTextContent("Something went wrong. Try again.");
  });
});

describe("reset password", () => {
  it("[UT-WEB-003] checks the length, can show the password, and confirms when saved", async () => {
    window.history.replaceState({}, "", "/reset?token=abc");
    const calls = fakeApi({
      "POST /auth/password/reset": [[400, refusal("bad_request", "This link has expired.")], [204]],
    });
    await renderPage(ResetPassword);
    const box = screen.getByTestId("reset-password");
    expect(box).toHaveAttribute("type", "password");
    await userEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(box).toHaveAttribute("type", "text");
    await userEvent.type(box, "short");
    await click("reset-submit");
    expect(box).toHaveAccessibleDescription("Use at least 8 characters.");
    expect(calls).toEqual([]);
    await userEvent.type(box, "-no-more");
    await click("reset-submit");
    expect(await screen.findByTestId("reset-error")).toHaveTextContent("This link has expired.");
    await click("reset-submit");
    expect(await screen.findByTestId("reset-done")).toBeInTheDocument();
    expect(calls[0].body).toEqual({ token: "abc", new_password: "short-no-more" });
    expect(screen.getByTestId("reset-signin")).toHaveAttribute("href", "/signin");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-015] asks for a new link when the address has no token", async () => {
    await renderPage(ResetPassword);
    expect(screen.getByRole("alert")).toHaveTextContent("This page needs the link from the email.");
    expect(screen.queryByTestId("reset-password")).toBeNull();
  });
});

describe("confirm the email address", () => {
  const USER = { id: 1, email: "rina@example.com", needs_email_verification: true } as User;

  it("[UT-WEB-015] shows the address, takes the code, and opens the page the person wanted", async () => {
    startSession(USER);
    const calls = fakeApi({ "POST /auth/email/verify": [[200, { ...USER, needs_email_verification: false }]] });
    const opened = await renderPage(VerifyEmail, "/?next=%2Fcreate");
    expect(screen.getByTestId("email-gate")).toHaveTextContent("rina@example.com");
    await userEvent.type(screen.getByTestId("email-code"), "123456{Enter}");
    await waitFor(() => {
      expect(opened).toEqual(["/create"]);
    });
    expect(calls).toEqual([{ call: "POST /auth/email/verify", body: { code: "123456" } }]);
    expect(knownUser()?.needs_email_verification).toBe(false);
    expect(screen.getByText("Email confirmed. You can create ads now.")).toBeInTheDocument();
  });

  it("[UT-WEB-015] says that a link was too old, sends a new code, and can sign out", async () => {
    startSession(USER);
    const calls = fakeApi({ "POST /auth/email/send": [[204]], "POST /auth/logout": [[204]] });
    const opened = await renderPage(VerifyEmail, "/?email_link=invalid");
    expect(screen.getByText(/The link in the email no longer works/)).toBeInTheDocument();
    await click("email-code-resend");
    expect(await screen.findByTestId("email-code-sent")).toHaveTextContent("A new code is on its way.");
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await waitFor(() => {
      expect(opened).toEqual(["/"]);
    });
    expect(calls.map(({ call }) => call)).toEqual(["POST /auth/email/send", "POST /auth/logout"]);
    expect(knownUser()).toBeNull();
  });
});
