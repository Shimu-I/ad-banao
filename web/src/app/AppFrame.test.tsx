import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { queryClient } from "@/shared/api/queryClient";
import { setLang } from "@/shared/i18n";
import { accessibilityProblems } from "@/shared/testing/axe";
import { fakeApi, renderPage } from "@/shared/testing/renderPage";

import { AppFrame } from "./AppFrame";

const ANN = { id: 1, email: "ann@shop.test", display_name: "Ann", role: "user", has_avatar: false };

beforeEach(() => {
  queryClient.clear();
  setLang("en");
});

describe("the frame around the signed-in pages", () => {
  it("[UT-WEB-029] links the pages, follows the language and signs out to the home page", async () => {
    const calls = fakeApi({
      "GET /users/me": [[200, ANN]],
      "GET /notifications": [[200, { items: [], unread: 0, next_cursor: null }]],
      "POST /auth/logout": [[204]],
    });
    const opened = await renderPage(AppFrame);
    const links = screen.getByRole("navigation", { name: "Main" });
    expect(links).toHaveTextContent("DashboardBrandsProductsCreate an ad");
    await userEvent.click(await screen.findByTestId("avatar"));
    expect(await accessibilityProblems()).toEqual([]);
    await userEvent.click(screen.getByTestId("lang-toggle"));
    expect(links).toHaveTextContent("ব্র্যান্ড");
    await userEvent.click(screen.getByTestId("avatar"));
    await userEvent.click(screen.getByTestId("sign-out"));
    expect(calls.map(({ call }) => call)).toContain("POST /auth/logout");
    expect(opened).toEqual(["/"]);
  });
});
