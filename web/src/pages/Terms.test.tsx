import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Terms } from "./Terms";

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
});
