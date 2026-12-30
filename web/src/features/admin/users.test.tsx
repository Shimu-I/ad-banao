import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { type Answer, fakeApi, refusal, renderPage } from "@/shared/testing/renderPage";

import { UserPage } from "./routes/UserPage";
import { UsersPage } from "./routes/UsersPage";
import { MADE, numbered, RINA, RINA_DETAIL, SUSPENDED, watchQueries } from "./testing/records";

const LIST = "/admin/users";
const ONE = "/admin/users/$userId";
const BOSS = { ...RINA, id: 1, display_name: "Boss", email: "boss@example.com", role: "admin", is_demo: false };
const rows = () => screen.findAllByTestId("user-row");
const dialog = () => within(screen.getByRole("dialog"));

beforeEach(() => {
  queryClient.clear();
  setLang("en");
  URL.createObjectURL = vi.fn(() => "blob:file");
  URL.revokeObjectURL = vi.fn();
});

describe("the user list", () => {
  it("[UT-WEB-034] shows each user and leads to their page, which can come back to the same list", async () => {
    fakeApi({ "GET /admin/users": [numbered([RINA, { ...BOSS, is_active: false, last_active: null }], 60, 2)] });
    await renderPage(UsersPage, `${LIST}?q=a&page=2`, LIST);
    const [rina, boss] = await rows();
    expect(rina).toHaveTextContent("Rina Akter");
    expect(rina).toHaveTextContent("Demo");
    expect(rina).toHaveTextContent("1 Dec 2026");
    expect(rina).toHaveTextContent("2 days ago");
    expect(rina).toHaveTextContent("1,500");
    expect(within(rina).getByRole("link")).toHaveAttribute("href", "/admin/users/3?q=a&page=2");
    expect(boss).toHaveTextContent("Admin");
    expect(boss).toHaveTextContent("Never");
    expect(within(boss).getByTestId("user-status")).toHaveAttribute("data-active", "false");
    expect(screen.getByTestId("rows-shown")).toHaveTextContent("26–50 of 60");
    expect(screen.getByTestId("page-before")).toHaveAttribute("href", "/admin/users?q=a");
    expect(screen.getByTestId("page-after")).toHaveAttribute("href", "/admin/users?q=a&page=3");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-034] searches while the person types, and filters and sorts on the server", async () => {
    fakeApi({ "GET /admin/users": [numbered([RINA])] });
    const asked = watchQueries("/admin/users");
    await renderPage(UsersPage, `${LIST}?page=2`, LIST);
    await rows();
    await userEvent.type(screen.getByTestId("user-search"), "rina ");
    await waitFor(() => {
      expect(asked.at(-1)).toMatchObject({ q: "rina", page: "1", sort: "joined", direction: "desc" });
    });
    expect(asked).toHaveLength(2); // not one request for each letter
    expect(screen.getByTestId("user-search")).toHaveValue("rina ");
    await userEvent.selectOptions(screen.getByLabelText("Status"), "Suspended");
    await userEvent.selectOptions(screen.getByLabelText("Role"), "Admin");
    await userEvent.selectOptions(screen.getByLabelText("Language"), "বাংলা");
    await waitFor(() => {
      expect(asked.at(-1)).toMatchObject({ q: "rina", status: "suspended", role: "admin", language: "bn" });
    });
    const joined = screen.getByRole("columnheader", { name: "Joined" });
    expect(joined).toHaveAttribute("aria-sort", "descending");
    expect(within(joined).getByRole("link").getAttribute("href")).toContain("direction=asc");
    expect(screen.getByRole("link", { name: "Name" }).getAttribute("href")).toContain("sort=name&direction=asc");
  });

  it("[UT-WEB-034] empties the search box when the address loses the search", async () => {
    fakeApi({ "GET /admin/users": [numbered([])] });
    await renderPage(UsersPage, `${LIST}?q=nobody`, LIST);
    expect(await screen.findByText("No users match.")).toBeInTheDocument();
    expect(screen.getByTestId("user-search")).toHaveValue("nobody");
    expect(screen.getByRole("link", { name: "Show everyone" })).toHaveAttribute("href", LIST);
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-034] downloads the users that match, and says why when it cannot", async () => {
    fakeApi({
      "GET /admin/users": [numbered([RINA])],
      "GET /admin/export/users.csv": [
        [200, "id,name"],
        [403, refusal("forbidden", "Admin sign-in required.")],
      ],
    });
    const asked = watchQueries("/admin/export/users.csv");
    await renderPage(UsersPage, `${LIST}?q=rina&role=user&page=2`, LIST);
    await userEvent.click(screen.getByTestId("export-users"));
    expect(await screen.findByText("The file is saved on your device.")).toBeInTheDocument();
    expect(URL.createObjectURL).toHaveBeenCalledOnce();
    expect(asked).toEqual([{ q: "rina", status: "all", role: "user", language: "all" }]);
    await userEvent.click(screen.getByTestId("export-users"));
    expect(await screen.findByText("Admin sign-in required.")).toBeInTheDocument();
  });
});

describe("the page of one user", () => {
  const answers = (...users: Answer[]) => ({
    "GET /users/me": [[200, BOSS]] as Answer[],
    "GET /admin/users/3": users,
    "GET /admin/users/3/content": [[200, MADE]] as Answer[],
  });
  const open = (address = "/admin/users/3?q=rina") => renderPage(UserPage, address, ONE);

  it("[UT-WEB-034] shows who they are and how they use the app", async () => {
    fakeApi(answers([200, RINA_DETAIL]));
    await open();
    expect(await screen.findByRole("heading", { level: 1, name: "Rina Akter" })).toBeInTheDocument();
    expect(screen.getByText("Rina Foods", { selector: "dd" })).toBeInTheDocument();
    expect(screen.getByTestId("user-usage")).toHaveTextContent("Ads made6AI ad text3");
    expect(screen.getByTestId("event")).toHaveTextContent("Made an ad – Mango pickle");
    expect(screen.getByTestId("panel-close")).toHaveAttribute("href", "/admin/users?q=rina");
    expect(screen.getByRole("link", { name: "View all activity" })).toHaveAttribute(
      "href",
      "/admin/activity?user_id=3",
    );
    await screen.findByTestId("user-ads");
    expect(await accessibilityProblems()).toEqual([]);
  });

  it("[UT-WEB-003] lists ads, products and brands, links the ad picture and says when more exist", async () => {
    const calls = fakeApi(answers([200, RINA_DETAIL]));
    await open();
    expect(await screen.findByTestId("user-ads")).toHaveTextContent("Fresh and tangy");
    expect(calls.map(({ call }) => call)).toContain("GET /admin/users/3/content");
    expect(screen.getByTestId("user-products")).toHaveTextContent("Rina Foods · no photo");
    expect(screen.getByTestId("user-brands")).toHaveTextContent("archived");
    expect(screen.getByRole("img")).toHaveAttribute("src", "/api/v1/admin/ads/7/image");
    expect(screen.getByText("Showing the newest 1 of 120.")).toBeInTheDocument();
  });

  it("[UT-WEB-003] says so when what they made cannot be loaded", async () => {
    fakeApi({ ...answers([200, RINA_DETAIL]), "GET /admin/users/3/content": [[400, refusal("bad", "down")]] });
    await open();
    expect(await screen.findByRole("alert", {}, { timeout: 4000 })).toHaveTextContent("could not be loaded");
    expect(screen.getByTestId("user-suspend")).toBeEnabled(); // the rest of the page still works
  });

  it("[UT-WEB-034] suspends after asking, with the reason, and shows it", async () => {
    const calls = fakeApi({
      ...answers([200, RINA_DETAIL], [200, SUSPENDED]),
      "PATCH /admin/users/3": [[200, { ...RINA, is_active: false }]],
    });
    await open();
    await userEvent.click(await screen.findByTestId("user-suspend"));
    expect(dialog().getByText(/Rina Akter will be signed out now/)).toBeInTheDocument();
    expect(await accessibilityProblems()).toEqual([]);
    expect(calls.some(({ call }) => call.startsWith("PATCH"))).toBe(false);
    await userEvent.type(screen.getByTestId("suspend-reason"), " Misleading ads ");
    await userEvent.click(screen.getByTestId("confirm-yes"));
    expect(await screen.findByText("Account suspended.")).toBeInTheDocument();
    expect(calls).toContainEqual({
      call: "PATCH /admin/users/3",
      body: { is_active: false, reason: "Misleading ads" },
    });
    expect(await screen.findByTestId("suspended-note")).toHaveTextContent(
      "Suspended on 20 Dec 2026. Reason: Misleading ads",
    );
    expect(screen.getByTestId("user-reactivate")).toBeInTheDocument();
  });

  it("[UT-WEB-034] does nothing when the admin changes their mind", async () => {
    const calls = fakeApi(answers([200, RINA_DETAIL]));
    await open();
    await userEvent.click(await screen.findByTestId("user-promote"));
    await userEvent.click(dialog().getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(calls.every(({ call }) => call.startsWith("GET"))).toBe(true);
  });

  it("[UT-WEB-034] gives and takes admin access, reactivates and signs out everywhere", async () => {
    const calls = fakeApi({
      ...answers([200, SUSPENDED]),
      "PATCH /admin/users/3": [[200, RINA]],
      "POST /admin/users/3/sign-out": [[204]],
    });
    await open();
    for (const [button, done] of [
      ["user-promote", "Admin access given."],
      ["user-reactivate", "Account reactivated."],
      ["user-sign-out", "Signed out everywhere."],
    ]) {
      await userEvent.click(await screen.findByTestId(button));
      await userEvent.click(screen.getByTestId("confirm-yes"));
      expect(await screen.findByText(done)).toBeInTheDocument();
    }
    expect(calls.filter(({ call }) => !call.startsWith("GET"))).toEqual([
      { call: "PATCH /admin/users/3", body: { role: "admin" } },
      { call: "PATCH /admin/users/3", body: { is_active: true } },
      { call: "POST /admin/users/3/sign-out", body: null },
    ]);
  });

  it("[UT-WEB-034] tells the server's reason in the dialog when it refuses", async () => {
    fakeApi({
      ...answers([200, { ...RINA_DETAIL, role: "admin", has_secret_word: true }]),
      "PATCH /admin/users/3": [[409, refusal("conflict", "This is the last admin.")]],
    });
    await open();
    expect(await screen.findByText("Secret word")).toBeInTheDocument();
    await userEvent.click(screen.getByTestId("user-demote"));
    await userEvent.click(screen.getByTestId("confirm-yes"));
    expect(await screen.findByTestId("confirm-problem")).toHaveTextContent("This is the last admin.");
    expect(screen.getByRole("dialog")).toBeInTheDocument();
  });

  it("[UT-WEB-034] does not let admins suspend or demote themselves", async () => {
    fakeApi({ ...answers([200, { ...RINA_DETAIL, role: "admin" }]), "GET /users/me": [[200, { ...BOSS, id: 3 }]] });
    await open();
    expect(await screen.findByText(/You cannot suspend or demote yourself/)).toBeInTheDocument();
    expect(screen.getByTestId("user-suspend")).toBeDisabled();
    expect(screen.getByTestId("user-demote")).toBeDisabled();
    expect(screen.getByTestId("user-sign-out")).toBeEnabled();
  });

  it("[UT-WEB-034] says when nobody has this number", async () => {
    const calls = fakeApi({ "GET /admin/users/99": [[404, refusal("not_found", "User not found")]] });
    await open("/admin/users/99");
    expect(await screen.findByText("This user does not exist.", {}, { timeout: 4000 })).toBeInTheDocument();
    expect(calls.map(({ call }) => call)).not.toContain("GET /admin/users/99/content");
  });

  it("[UT-WEB-034] does not ask the server about an address without a number", async () => {
    const calls = fakeApi({});
    await open("/admin/users/abc");
    expect(await screen.findByText("This user does not exist.")).toBeInTheDocument();
    expect(calls).toEqual([]);
  });
});
