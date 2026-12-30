import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Privacy } from "./Privacy";

describe("Privacy notice", () => {
  it("[UT-WEB-007] says what is kept, the AI and email services, and that a copy of a photo may be sent to an AI", () => {
    render(<Privacy />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Privacy notice");
    for (const heading of ["What we keep", "Email", "AI services", "Where it is stored", "Your choices"]) {
      expect(screen.getByRole("heading", { name: heading })).toBeTruthy();
    }
    expect(document.body.textContent).toContain("we may send a small copy of it to Cloudflare or Google Gemini");
    expect(document.body.textContent).toContain("Gmail");
    expect(screen.getByRole("link", { name: "Read the Terms" }).getAttribute("href")).toBe("/terms");
  });
});
