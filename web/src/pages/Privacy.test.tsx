import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Privacy } from "./Privacy";

describe("Privacy notice", () => {
  it("says what is kept, the AI and email services, and that photos are not sent to an AI", () => {
    render(<Privacy />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Privacy notice");
    for (const heading of ["What we keep", "Email", "AI services", "Where it is stored", "Your choices"]) {
      expect(screen.getByRole("heading", { name: heading })).toBeTruthy();
    }
    expect(document.body.textContent).toContain("Your photos are not sent to an AI service");
    expect(document.body.textContent).toContain("Mailjet");
    expect(screen.getByRole("link", { name: "Read the Terms" }).getAttribute("href")).toBe("/next/terms");
  });
});
