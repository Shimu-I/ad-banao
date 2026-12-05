import { render } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { LegacyHome } from "./LegacyHome";
import html from "./home.html?raw";

vi.mock("./home", () => ({ runLegacyHome: vi.fn() }));

describe("LegacyHome (the old home page inside React)", () => {
  it("renders the header, the demo form, the sections and the footer", () => {
    const { container } = render(<LegacyHome />);
    for (const id of ["adForm", "ad", "features", "how", "examples", "faq", "themeBtn", "langBtn", "authView"]) {
      expect(container.querySelector(`#${id}`), id).not.toBeNull();
    }
    expect(container.querySelector("h1")?.textContent).toContain("product details");
    expect(container.querySelector("footer")).not.toBeNull();
  });

  it("links to the old pages and pictures by absolute path, so they work under /next/", () => {
    expect(html).not.toMatch(/(?:href|src)="(?:assets|auth)\//);
    expect(html).not.toMatch(/href="(?:dashboard|create|profile|admin)\.html"/);
    expect(html).toContain('href="/next/dashboard"');
    expect(html).toContain('src="/assets/img/');
  });
});
