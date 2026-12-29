import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { accessibilityProblems } from "@/shared/testing/axe";

import { SignUp } from "./routes/SignUp";
import { knownUser } from "./session";
import { type Answer, fakeApi, refusal, renderPage } from "./testing/renderPage";

const USER = { id: 1, email: "mita@gmail.com", needs_email_verification: false };
const PENDING: Answer = [
  202,
  { status: "code_sent", email: "mita@gmail.com", signup_token: "tok", code_minutes: 10, resend_after: 60 },
];
const click = (id: string) => userEvent.click(screen.getByTestId(id));

async function fill(email: string, password = "blue-River-42"): Promise<void> {
  await userEvent.type(screen.getByTestId("signup-email"), email);
  await userEvent.type(screen.getByTestId("signup-password"), password);
  await click("signup-terms");
  await click("signup-submit");
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  queryClient.clear();
});

describe("sign up", () => {
  it("[UT-WEB-015] waits for the emailed code: only the right one signs in", async () => {
    const calls = fakeApi({
      "POST /auth/signup": [PENDING],
      "POST /auth/signup/verify": [
        [400, refusal("bad_request", "That code is not right.")],
        [201, USER],
      ],
    });
    const opened = await renderPage(SignUp);
    await fill("mita@gmail.com");
    expect(await screen.findByTestId("signup-code-intro")).toHaveTextContent("mita@gmail.com");
    expect(screen.getByTestId("signup-code")).toHaveFocus();
    expect(knownUser()).toBeNull();
    expect(calls[0].body).toMatchObject({ display_name: "mita", confirm_email_domain: false });

    await userEvent.type(screen.getByTestId("signup-code"), "12a");
    await click("signup-code-submit");
    expect(screen.getByTestId("signup-code-invalid")).toHaveTextContent("Type the 6 digits");
    expect(calls).toHaveLength(1);

    await userEvent.type(screen.getByTestId("signup-code"), "3-4567");
    expect(screen.getByTestId("signup-code")).toHaveValue("123456");
    await click("signup-code-submit");
    expect(await screen.findByTestId("signup-code-error")).toHaveTextContent("That code is not right.");
    expect(opened).toEqual([]);
    expect(await accessibilityProblems()).toEqual([]);

    await click("signup-code-submit");
    await waitFor(() => {
      expect(opened).toEqual(["/dashboard"]);
    });
    expect(knownUser()).toEqual(USER);
    expect(screen.getByText("Email confirmed. You can create ads now.")).toBeInTheDocument();
  });

  it("[UT-WEB-015] signs in at once when the server has no email set up", async () => {
    fakeApi({ "POST /auth/signup": [[201, USER]] });
    const opened = await renderPage(SignUp, "/?next=%2Fcreate");
    await fill("mita@gmail.com");
    await waitFor(() => {
      expect(opened).toEqual(["/create"]);
    });
  });

  it("[UT-WEB-015] asks for an address, a long enough password and the terms", async () => {
    const calls = fakeApi({});
    await renderPage(SignUp);
    await click("signup-submit");
    expect(screen.getByTestId("signup-email")).toHaveAccessibleDescription("Enter a valid email address.");
    expect(screen.getByTestId("signup-password")).toHaveAccessibleDescription("Use at least 8 characters.");
    expect(screen.getByTestId("signup-terms")).toHaveAccessibleDescription("Please agree to continue.");
    expect(calls).toEqual([]);
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-015] puts a refused address under its box, and other refusals above the button", async () => {
    fakeApi({
      "POST /auth/signup": [
        [422, refusal("disposable_email", "no")],
        [409, refusal("conflict", "taken")],
        [422, refusal("validation_error", "Check", [{ msg: "Value error, This password is too common." }])],
      ],
    });
    await renderPage(SignUp);
    await fill("x@mailinator.com");
    expect(await screen.findByTestId("signup-email-error")).toHaveTextContent("Use a permanent email address.");
    expect(screen.queryByTestId("signup-error")).toBeNull();
    await userEvent.type(screen.getByTestId("signup-email"), "x");
    expect(screen.queryByTestId("signup-email-error")).toBeNull();
    await click("signup-submit");
    expect(await screen.findByTestId("signup-error")).toHaveTextContent("An account with this email already exists.");
    await click("signup-submit");
    await waitFor(() => {
      expect(screen.getByTestId("signup-error")).toHaveTextContent(/^This password is too common\.$/);
    });
  });

  it("[UT-WEB-015] offers the domain it thinks was meant, and lets the person keep their own", async () => {
    const calls = fakeApi({
      "POST /auth/signup": [
        [422, refusal("email_typo", "?", { suggestion: "gmail.com" })],
        [422, refusal("email_typo", "?", { suggestion: "gmail.com" })],
        PENDING,
      ],
    });
    await renderPage(SignUp);
    await fill("mita@gmal.com");
    await userEvent.click(await screen.findByTestId("signup-use-suggestion"));
    expect(screen.getByTestId("signup-email")).toHaveValue("mita@gmail.com");
    expect(screen.queryByTestId("signup-email-error")).toBeNull();
    await click("signup-submit");
    await userEvent.click(await screen.findByTestId("signup-keep-domain"));
    expect(await screen.findByTestId("signup-code")).toBeInTheDocument();
    expect(calls.map(({ body }) => (body as { confirm_email_domain: boolean }).confirm_email_domain)).toEqual([
      false,
      false,
      true,
    ]);
  });

  it("[UT-WEB-015] sends a new code after the wait, and goes back to the form when the sign-up is gone", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    fakeApi({
      "POST /auth/signup": [PENDING],
      "POST /auth/signup/resend": [
        [204],
        [429, refusal("rate_limited", "Please wait 42 seconds before asking for another code.")],
        [404, refusal("not_found", "This sign-up is too old. Start again.")],
      ],
    });
    await renderPage(SignUp);
    await fill("mita@gmail.com");
    await screen.findByTestId("signup-code");
    const resend = () => screen.getByTestId("signup-code-resend");
    const pass = async (seconds: number) => {
      for (let second = 0; second < seconds; second++)
        await act(async () => {
          await vi.advanceTimersByTimeAsync(1000);
        });
    };
    expect(resend()).toBeDisabled();
    await pass(61);
    expect(resend()).toHaveTextContent("Send the code again");
    await userEvent.click(resend());
    expect(await screen.findByTestId("signup-code-sent")).toHaveTextContent("A new code is on its way.");
    expect(resend()).toBeDisabled();
    await pass(61);
    await userEvent.click(resend());
    await waitFor(() => {
      expect(resend()).toHaveTextContent("Send again in 42s");
    });
    await pass(43);
    await userEvent.click(resend());
    expect(await screen.findByTestId("signup-error")).toHaveTextContent("This sign-up is too old.");
  });

  it("[UT-WEB-015] goes back to the form for a different address", async () => {
    fakeApi({ "POST /auth/signup": [PENDING] });
    await renderPage(SignUp);
    await fill("mita@gmail.com");
    await userEvent.click(await screen.findByTestId("signup-code-back"));
    expect(screen.getByTestId("signup-email")).toBeInTheDocument();
  });
});
