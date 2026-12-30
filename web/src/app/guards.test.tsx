import { RouterProvider } from "@tanstack/react-router";
import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { ToastProvider } from "@/shared/ui";

import { router } from "./router";

/** What GET /users/me answers: a person, or the status of a refusal. */
function signedInAs(answer: Record<string, unknown> | 401 | 403): void {
  const body =
    typeof answer === "number" ? { error: { code: "x", message: "This account has been suspended." } } : answer;
  vi.stubGlobal("fetch", () =>
    Promise.resolve(new Response(JSON.stringify(body), { status: typeof answer === "number" ? answer : 200 })),
  );
}

/** Opens an address and returns the one the router ends at. */
async function open(address: string): Promise<string> {
  router.history.push(address);
  await router.load();
  return router.history.location.href;
}

const PERSON = { id: 1, email: "rina@example.com", role: "user", needs_email_verification: false };

beforeEach(() => {
  queryClient.clear();
  vi.stubGlobal("scrollTo", () => undefined);
});
afterEach(() => {
  vi.unstubAllGlobals();
});

describe("the guard in front of a page", () => {
  it.each([
    ["/create?ad=3", "/signin?next=%2Fcreate%3Fad%3D3"],
    ["/dashboard", "/signin?next=%2Fdashboard"],
    ["/profile", "/signin?next=%2Fprofile"],
    ["/admin", "/admin-login?next=%2Fadmin"],
    ["/verify-email", "/signin"],
    ["/verify-email?email_link=invalid", "/signin?reason=link"],
  ])("[UT-WEB-016] sends a visitor from %s to %s", async (from, to) => {
    signedInAs(401);
    expect(await open(from)).toBe(to);
  });

  it("[UT-WEB-036] opens the admin pages only to an admin who signed in with the secret word", async () => {
    const answers = { me: { ...PERSON, role: "admin" }, session: 403 };
    vi.stubGlobal("fetch", (request: Request) =>
      Promise.resolve(
        request.url.endsWith("/admin/session")
          ? new Response(answers.session === 204 ? null : "{}", { status: answers.session })
          : new Response(JSON.stringify(answers.me), { status: 200 }),
      ),
    );
    expect(await open("/admin/users?q=rina")).toBe("/admin-login?next=%2Fadmin%2Fusers%3Fq%3Drina");
    answers.session = 204;
    queryClient.clear(); // as signing in does
    expect(await open("/admin/users?q=rina")).toBe("/admin/users?q=rina");
  });

  it("[UT-WEB-016] tells a suspended person why", async () => {
    signedInAs(403);
    expect(await open("/dashboard")).toBe("/signin?next=%2Fdashboard&reason=suspended");
  });

  it("[UT-WEB-016] asks who is signed in once for several pages", async () => {
    signedInAs(PERSON);
    const asked = vi.spyOn(globalThis, "fetch");
    expect(await open("/profile")).toBe("/profile");
    expect(await open("/create?ad=3")).toBe("/create?ad=3");
    expect(asked).toHaveBeenCalledOnce();
  });

  it("[UT-WEB-016] sends a person with an unconfirmed address to confirm it, but not from their profile", async () => {
    signedInAs({ ...PERSON, needs_email_verification: true });
    expect(await open("/create")).toBe("/verify-email?next=%2Fcreate");
    expect(await open("/profile")).toBe("/profile");
  });

  it.each([
    ["/signin?next=%2Fcreate%3Fad%3D3", "/create?ad=3"],
    ["/signin?next=https%3A%2F%2Fevil.example", "/dashboard"],
    ["/signup", "/dashboard"],
    ["/verify-email", "/dashboard"],
  ])("[UT-WEB-016] sends a signed-in person on from %s to %s", async (from, to) => {
    signedInAs(PERSON);
    expect(await open(from)).toBe(to);
  });

  it.each([
    ["/#signin", "/signin"],
    ["/#signup", "/signup"],
    ["/?email_link=invalid", "/signin?reason=link"],
    ["/#faq", "/#faq"],
  ])("[UT-WEB-016] follows the older link %s to %s", async (from, to) => {
    signedInAs(401);
    expect(await open(from)).toBe(to);
  });

  it("[UT-WEB-016] shows the error screen's way on when the server cannot say who is signed in", async () => {
    vi.stubGlobal("fetch", () => Promise.resolve(new Response("{}", { status: 500 })));
    await open("/dashboard");
    expect(router.state.matches.at(-1)?.status).toBe("error");
  });
});

it("[UT-WEB-016] says that the address is confirmed when the emailed link opened the page, once", async () => {
  signedInAs(401);
  await open("/forgot?verified=1");
  render(
    <ToastProvider>
      <RouterProvider router={router} />
    </ToastProvider>,
  );
  expect(await screen.findByText("Email confirmed. You can create ads now.")).toBeInTheDocument();
  await waitFor(() => {
    expect(router.history.location.href).toBe("/forgot");
  });
});
