import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import i18n from "@/i18n";
import { Terms } from "./Terms";

afterEach(async () => {
  await i18n.changeLanguage("en");
});

describe("Terms of use", () => {
  it("says what the site is, who is responsible for ads, and links to the privacy notice", () => {
    render(<Terms />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Terms of use");
    for (const heading of ["What AdBanao is", "Your ads", "No guarantee"]) {
      expect(screen.getByRole("heading", { name: heading })).toBeTruthy();
    }
    expect(document.body.textContent).toContain("you are responsible for what you publish");
    const link = screen.getByRole("link", { name: "Read the Privacy notice" });
    expect(link.getAttribute("href")).toBe("/next/privacy");
  });

  it("[UT-WEB-003] can be read in Bangla and switched back", async () => {
    render(<Terms />);
    fireEvent.click(screen.getByTestId("lang-switch"));
    await screen.findByRole("heading", { level: 1, name: "ব্যবহারের শর্ত" });
    expect(screen.getByRole("heading", { name: "AdBanao কী" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "গোপনীয়তা নীতি পড়ুন" })).toBeTruthy();
    fireEvent.click(screen.getByTestId("lang-switch"));
    await screen.findByRole("heading", { level: 1, name: "Terms of use" });
  });
});
