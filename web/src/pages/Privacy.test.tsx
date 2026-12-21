import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import i18n from "@/i18n";
import { Privacy } from "./Privacy";

afterEach(async () => {
  await i18n.changeLanguage("en");
});

describe("Privacy notice", () => {
  it("says what is kept, the AI and email services, and that photos are not sent to an AI", () => {
    render(<Privacy />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Privacy notice");
    for (const heading of ["What we keep", "Email", "AI services", "Where it is stored", "Your choices"]) {
      expect(screen.getByRole("heading", { name: heading })).toBeTruthy();
    }
    expect(document.body.textContent).toContain("Your photos are not sent to an AI service");
    expect(document.body.textContent).toContain("Gmail");
    expect(screen.getByRole("link", { name: "Read the Terms" }).getAttribute("href")).toBe("/next/terms");
  });

  it("[UT-WEB-003] can be read in Bangla and switched back", async () => {
    render(<Privacy />);
    fireEvent.click(screen.getByTestId("lang-switch"));
    await screen.findByRole("heading", { level: 1, name: "গোপনীয়তা নীতি" });
    expect(screen.getByRole("heading", { name: "আমরা যা রাখি" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "ব্যবহারের শর্ত পড়ুন" })).toBeTruthy();
    fireEvent.click(screen.getByTestId("lang-switch"));
    await screen.findByRole("heading", { level: 1, name: "Privacy notice" });
  });
});
