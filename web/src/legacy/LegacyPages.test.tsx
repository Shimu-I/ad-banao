import type { ReactElement } from "react";
import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { LegacyAdmin, LegacyAdminLogin, LegacyCreate, LegacyDashboard, LegacyProfile } from "./pages";
import adminHtml from "./pages/admin.html?raw";
import adminLoginHtml from "./pages/admin-login.html?raw";
import createHtml from "./pages/create.html?raw";
import dashboardHtml from "./pages/dashboard.html?raw";
import profileHtml from "./pages/profile.html?raw";

vi.mock("./pages/profile", () => ({ run: vi.fn() }));
vi.mock("./pages/dashboard", () => ({ run: vi.fn() }));
vi.mock("./pages/create", () => ({ run: vi.fn() }));
vi.mock("./pages/admin", () => ({ run: vi.fn() }));
vi.mock("./pages/admin-login", () => ({ run: vi.fn() }));

describe("the old pages inside React", () => {
  it("each page renders its markup", () => {
    const cases: Array<[() => ReactElement, string]> = [
      [LegacyProfile, "#avatarBtn"],
      [LegacyDashboard, "#dashBtn"],
      [LegacyCreate, "#toast"],
      [LegacyAdmin, "#signOutBtn"],
      [LegacyAdminLogin, "#email"],
    ];
    for (const [Page, selector] of cases) {
      const { container, unmount } = render(<Page />);
      expect(container.querySelector(selector), selector).not.toBeNull();
      unmount();
    }
  });

  it("links point at the React routes, not at the old .html files", () => {
    for (const html of [profileHtml, dashboardHtml, createHtml, adminHtml, adminLoginHtml]) {
      expect(html).not.toMatch(/(?:href|src)="(?:index|profile|create|dashboard|admin|admin-login)\.html/);
      expect(html).not.toMatch(/(?:href|src)="(?:assets|auth)\//);
    }
    expect(profileHtml).toContain('href="/next/');
  });

  it("the create page has Remove background with Keep and Undo, all hidden until they are needed", () => {
    const { container, unmount } = render(<LegacyCreate />);
    for (const id of ["cut", "cutPrev", "cutRevert"]) {
      expect(container.querySelector(`#${id}`), id).toHaveAttribute("hidden");
    }
    for (const id of ["rmBg", "cutKeep", "cutUndo"]) expect(container.querySelector(`#${id}`), id).not.toBeNull();
    unmount();
  });

  it("the create page has a background picker the user fills in, with nothing chosen for them", () => {
    const { container, unmount } = render(<LegacyCreate />);
    expect(container.querySelector("#bgs")).not.toBeNull();
    expect(container.querySelector("#bgs")?.children.length).toBe(0); // the buttons are drawn by the page script
    unmount();
  });

  it("the create page starts empty: no sample product, no demo row, and a place to say what was saved", () => {
    const { container, unmount } = render(<LegacyCreate />);
    for (const id of ["pname", "price", "unit"])
      expect((container.querySelector(`#${id}`) as HTMLInputElement).value, id).toBe("");
    expect(container.querySelector("#brand")?.tagName).toBe("INPUT");
    expect(container.querySelector("#brandList")).not.toBeNull();
    expect(container.querySelector("#demo")).toBeNull();
    expect(container.querySelector("#saveState")).not.toBeNull();
    expect(container.querySelector("#savedPic")).toHaveAttribute("hidden");
    unmount();
  });
});
