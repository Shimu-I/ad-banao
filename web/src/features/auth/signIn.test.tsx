import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";

import { AdminSignIn } from "./routes/AdminSignIn";
import { SignIn } from "./routes/SignIn";
import { knownUser } from "./session";
import { fakeApi, refusal, renderPage } from "./testing/renderPage";

const USER = { id: 1, email: "rina@example.com", needs_email_verification: false };
const type = (id: string, text: string) => userEvent.type(screen.getByTestId(id), text);
const click = (id: string) => userEvent.click(screen.getByTestId(id));

afterEach(() => {
  vi.unstubAllGlobals();
  queryClient.clear();
  setLang("en");
});

describe("sign in", () => {
  it("signs in and opens the page the person wanted", async () => {
    const calls = fakeApi({ "POST /auth/login": [[200, USER]] });
    const opened = await renderPage(SignIn, "/?next=%2Fcreate%3Fad%3D3");
    await waitFor(() => {
      expect(screen.getByTestId("signin-email")).toHaveFocus();
    });
    await type("signin-email", " rina@example.com ");
    await type("signin-password", "blue-River-42{Enter}");
    await waitFor(() => {
      expect(opened).toEqual(["/next/create?ad=3"]);
    });
    expect(calls).toEqual([
      { call: "POST /auth/login", body: { email: "rina@example.com", password: "blue-River-42" } },
    ]);
    expect(knownUser()).toEqual(USER);
  });

  it("asks for what is missing without calling the server", async () => {
    const calls = fakeApi({});
    await renderPage(SignIn);
    await type("signin-email", "rina");
    await click("signin-submit");
    expect(screen.getByTestId("signin-email")).toHaveAccessibleDescription("Enter a valid email address.");
    expect(screen.getByTestId("signin-password")).toHaveAccessibleDescription("Enter your password.");
    expect(calls).toEqual([]);
  });

  it("gives one answer for a wrong password, marks no field, and has no accessibility problems", async () => {
    fakeApi({ "POST /auth/login": [[401, refusal("not_signed_in", "Incorrect email or password.")]] });
    const opened = await renderPage(SignIn);
    await type("signin-email", "rina@example.com");
    await type("signin-password", "wrong");
    await click("signin-submit");
    expect(await screen.findByTestId("signin-error")).toHaveTextContent("Incorrect email or password.");
    expect(screen.getByTestId("signin-email")).toBeValid();
    expect(screen.getByTestId("signin-password")).toBeValid();
    expect(opened).toEqual([]);
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("uses the server's sentence, or its own when the server cannot be reached", async () => {
    fakeApi({ "POST /auth/login": [[429, refusal("rate_limited", "Too many tries. Wait a minute.")]] });
    await renderPage(SignIn);
    await type("signin-email", "rina@example.com");
    await type("signin-password", "wrong{Enter}");
    expect(await screen.findByTestId("signin-error")).toHaveTextContent("Too many tries. Wait a minute.");
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("offline")));
    await click("signin-submit");
    await waitFor(() => {
      expect(screen.getByTestId("signin-error")).toHaveTextContent("Cannot reach the server. Try again.");
    });
  });

  it.each([
    ["expired", "You were signed out."],
    ["suspended", "This account has been suspended."],
    ["link", "That link no longer works."],
  ])("says why it opened: %s", async (reason, words) => {
    await renderPage(SignIn, `/?reason=${reason}`);
    expect(screen.getByTestId("signin-reason")).toHaveTextContent(words);
  });

  it("speaks Bangla when asked, keeps the page wanted on the way to sign-up, and shows the password", async () => {
    await renderPage(SignIn, "/?next=%2Fcreate");
    expect(screen.getByTestId("signin-to-signup")).toHaveAttribute("href", "/next/signup?next=%2Fcreate");
    await userEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(screen.getByTestId("signin-password")).toHaveAttribute("type", "text");
    await click("lang-toggle");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("আবার স্বাগতম");
    expect(document.documentElement).toHaveAttribute("lang", "bn");
    expect(document.title).toBe("AdBanao – সাইন ইন");
  });

  it("changes between light and dark and remembers it", async () => {
    await renderPage(SignIn);
    await click("theme-toggle");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("adbanao-theme")).toBe("dark");
    await click("theme-toggle");
    expect(document.documentElement.dataset.theme).toBe("light");
  });
});

describe("admin sign in", () => {
  it("needs all three, sends them, and opens the console", async () => {
    const calls = fakeApi({ "POST /auth/admin-login": [[200, USER]] });
    const opened = await renderPage(AdminSignIn);
    await click("admin-signin");
    expect(screen.getByTestId("admin-secret")).toHaveAccessibleDescription(/Enter your secret word\./);
    expect(calls).toEqual([]);
    await type("admin-email", "boss@example.com");
    await type("admin-password", "blue-River-42");
    await type("admin-secret", "owl");
    await click("admin-signin");
    await waitFor(() => {
      expect(opened).toEqual(["/next/admin"]);
    });
    expect(calls[0].body).toEqual({ email: "boss@example.com", password: "blue-River-42", secret_word: "owl" });
  });

  it("gives one answer whatever was wrong, and empties the secret word", async () => {
    fakeApi({ "POST /auth/admin-login": [[401, refusal("not_signed_in", "no")]] });
    await renderPage(AdminSignIn, "/?reason=expired");
    expect(screen.getByText(/You were signed out/)).toBeInTheDocument();
    await type("admin-email", "boss@example.com");
    await type("admin-password", "wrong");
    await type("admin-secret", "owl{Enter}");
    expect(await screen.findByTestId("admin-error")).toHaveTextContent("Incorrect email, password or secret word.");
    expect(screen.getByTestId("admin-secret")).toHaveValue("");
    expect(await accessibilityProblems()).toEqual([]);
  });
});
